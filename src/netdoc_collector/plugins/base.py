"""Base plugin definitions and shared utilities for NetDoc collectors.

This module defines the abstract BasePlugin class and helpers used by the
vendor-specific collector plugins.
"""

import json
import logging
import re
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import TYPE_CHECKING, Any

from netmiko.exceptions import (
    NetmikoAuthenticationException,
    NetmikoBaseException,
    NetmikoTimeoutException,
    ReadTimeout,
)
from netmiko.utilities import get_structured_data
from nornir.core.exceptions import NornirSubTaskError
from nornir.core.task import MultiResult, Task
from nornir_netmiko.tasks import netmiko_send_command
from paramiko.ssh_exception import SSHException
from textfsm.parser import TextFSMError

from netdoc_collector.core.utils import safe_filename

if TYPE_CHECKING:
    from threading import Event

logger = logging.getLogger(__name__)

# VRF names come from devices and are inserted into commands.
_VRF_NAME = re.compile(r'[\w.:+@#=-]+')


class BasePlugin(ABC):
    """Base class of the vendor plugins."""

    def __init__(
        self,
        host_name: str,
        host_data: dict,
        report_path: Path | None,
        cmd_timeout: int,
    ):
        """Initialize the plugin with host context and output options.

        Args:
            host_name (str): Nornir host name used as the output key.
            host_data (dict): host inventory metadata including plugin mapping.
            report_path (Path | None): optional directory for debug output files.
            cmd_timeout (int): per-command timeout in seconds.
        """
        self.cancel_event: Event | None = None
        self.report_path = None
        self.host_name: str = host_name
        self.host_data: dict = host_data
        self.cmd_timeout: int = cmd_timeout
        self.throttle_commands: float = 0.2
        self.max_retries: int = 3
        # Set when the collection stops early: the outputs collected so far are incomplete.
        self.failed = False
        # Set once the session has been logged.
        self.connected = False

        if report_path:
            # Create a per-host report directory when output capture is enabled.
            self.report_path = report_path / safe_filename(host_name)
            self.report_path.mkdir(exist_ok=True, parents=True)

    def stop_collection(self, exc: Exception) -> None:
        """Mark the host as failed because an error interrupted the collection."""
        self.failed = True
        logger.error('Stopping collection on %s due to %s', self.host_name, type(exc).__name__)

    @staticmethod
    def parse_netmiko_output(raw_text, platform, cmd) -> None | list:
        """Parse raw Netmiko command output into structured data.

        Args:
            raw_text (str): raw device output returned by Netmiko.
            platform (str): Netmiko platform name used for parsing.
            cmd (str): command string used to identify the parser template.

        Returns:
            None | list: parsed output list, or None when parsing is unavailable.
        """
        try:
            parsed_text: list = get_structured_data(raw_text, platform=platform, command=cmd)
            if isinstance(parsed_text, list):
                # Valid output is a list.
                return parsed_text
        except TextFSMError:
            pass

        if 'Command authorization failed' in raw_text:
            logger.error('Cannot run command %s', cmd)

        return None

    def vrf_names(self, parsed_payload: dict, command: str, key: str = 'name') -> list[str]:
        """Return 'default' followed by the other VRFs found in the output of command.

        Names with unexpected characters are skipped, as they are inserted into commands.
        """
        names = ['default']
        for vrf in parsed_payload.get(command, []):
            name = vrf[key]
            if not _VRF_NAME.fullmatch(name):
                logger.warning('Skipping VRF %r on %s: unexpected name', name, self.host_name)
            elif name not in names:
                names.append(name)
        return names

    @staticmethod
    def slugify(text: str) -> str:
        """Normalize text into a slug suitable for filenames."""
        text = text.lower().strip()
        text = re.sub(r'[^\w\s-]', '', text)
        text = re.sub(r'[\s_-]+', '-', text)
        text = re.sub(r'^-+|-+$', '', text)
        return text

    @abstractmethod
    def collect(self, task: Task) -> dict[str, Any]:
        """Collect data from a device and return it in NetDoc format."""
        ...

    def log_connection(self, net_connect) -> None:
        """Log that the session is open and, over SSH, the banner sent before the login."""
        logger.info('Connected to %s', self.host_name)
        # Only an SSH channel has a transport.
        get_transport = getattr(getattr(net_connect, 'remote_conn', None), 'get_transport', None)
        if get_transport and (banner := get_transport().get_banner()):
            text = banner.decode(errors='replace').strip()
            logger.info('Authentication banner of %s:\n%s', self.host_name, text)

    def run_netmiko_cmd(self, task: Task, platform, cmd) -> tuple[str, None | list]:
        """Execute a Netmiko command and optionally parse its output.

        Args:
            task (Task): Nornir task context used to run the command.
            platform (str): Netmiko platform used for parsing.
            cmd (str): command string to execute on the device.

        Returns:
            tuple[str, None | list]: raw output and parsed structured output.
        """
        if self.cancel_event and self.cancel_event.is_set():
            raise RuntimeError(f'Job canceled: not running {cmd} on {self.host_name}')

        logger.info('Running netmiko command %s on %s', cmd, self.host_name)

        try:
            # Open or reuse the Netmiko connection.
            net_connect = task.host.get_connection('netmiko', task.nornir.config)
        except NetmikoAuthenticationException:
            logger.error('Authentication failed on %s', self.host_name)
            raise
        except NetmikoTimeoutException:
            logger.error('Timeout connecting to %s', self.host_name)
            raise
        except (SSHException, OSError) as e:
            logger.error('SSH/network error on %s: %s', self.host_name, e)
            raise

        if not self.connected:
            self.connected = True
            self.log_connection(net_connect)

        try:
            if net_connect.secret and not net_connect.check_enable_mode():
                logger.info('Entering enable mode on %s', self.host_name)
                net_connect.enable()
        except ValueError as e:
            logger.error('Enable failed on %s: %s', self.host_name, e)
            raise
        except (ReadTimeout, OSError) as e:
            logger.error('Session lost or timeout during enable on %s: %s', self.host_name, e)
            raise
        except NetmikoBaseException as e:
            logger.error('Netmiko error during enable on %s: %s', self.host_name, e)
            raise

        try:
            cmd_result: MultiResult = task.run(
                task=netmiko_send_command,
                command_string=cmd,
                use_timing=False,
                read_timeout=self.cmd_timeout,
                use_textfsm=False,
            )
            # Do not log the output: configurations contain device secrets.
            logger.debug('Command %s completed on %s', cmd, self.host_name)
        except NornirSubTaskError as e:
            inner = e.result.exception
            if isinstance(inner, NetmikoAuthenticationException):
                logger.error('Authentication failed on %s', self.host_name)
            elif isinstance(inner, NetmikoTimeoutException):
                logger.error('Timeout on %s running %s', self.host_name, cmd)
            else:
                logger.error('Error running command %s on %s: %s', cmd, self.host_name, inner)
            raise

        # Dump output files for debugging and later inspection.
        raw_text = cmd_result.result
        parsed_text = self.parse_netmiko_output(raw_text, platform, cmd)
        self.write_output(raw_text, cmd)
        self.write_output(parsed_text, cmd)

        if self.throttle_commands:
            logger.debug(
                'Throttling command execution for %s seconds on %s',
                self.throttle_commands,
                self.host_name,
            )
            time.sleep(self.throttle_commands)

        return raw_text, parsed_text

    def run_with_aaa_retry(
        self, task: Task, platform, cmd
    ) -> tuple[str, None | list] | tuple[None, None]:
        """Run a command, retrying while the device answers with an AAA authorization error.

        Returns:
            tuple: as run_netmiko_cmd, or (None, None) when every attempt failed.
        """
        for _ in range(self.max_retries):
            raw_output, parsed_output = self.run_netmiko_cmd(task, platform, cmd)
            if raw_output is not None and 'AAA authorization failed' not in raw_output:
                return raw_output, parsed_output
            logger.error('AAA authorization error running %s on %s', cmd, self.host_name)
        return None, None

    def write_output(self, content, log) -> None:
        """Write raw or structured command output to the report path.

        Args:
            content (str | dict | list): raw or parsed command output.
            log (str): command name used to build the filename.
        """
        if not self.report_path:
            # Write output only when a report path is available.
            return
        if not content:
            # Skip empty content.
            return

        log_file = self.slugify(log)

        if isinstance(content, dict | list):
            # Write a JSON file.
            with open(self.report_path / Path(f'{log_file}.json'), 'w', encoding='utf-8') as fh:
                json.dump(content, fh, indent=2)
            return

        # Write a text file.
        with open(self.report_path / Path(f'{log_file}.raw'), 'w', encoding='utf-8') as fh:
            fh.write(content)
