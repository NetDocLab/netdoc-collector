"""The device boundary: everything above it (Nornir, plugins, parsers) is the real code."""
# Django must be set up before the backend modules are imported
# ruff: noqa: E402

import json
import os
from contextlib import nullcontext
from types import SimpleNamespace

import django
import pytest
from dotenv import load_dotenv

load_dotenv()
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'netdoc.settings.test')
django.setup()
from netmiko.exceptions import NetmikoAuthenticationException

INVALID_COMMAND = "% Invalid input detected at '^' marker."


class FakeDevice:
    """One simulated device, and the Netmiko connection to it."""

    def __init__(self, outputs=None, connect_error=None, enable_error=None):
        """Set the outputs and failures of the device."""
        # command -> output, exception to raise, or function returning the output
        self.outputs = outputs or {}
        self.connect_error = connect_error
        self.enable_error = enable_error
        self.commands: list[str] = []
        self.secret = ''
        self.device_type = None
        self.disconnected = False

    def check_enable_mode(self) -> bool:
        """Report enable mode, or fail with enable_error."""
        if self.enable_error:
            raise self.enable_error
        return True

    def send_command(self, command_string, **_kwargs):
        """Record the command and return its output."""
        self.commands.append(command_string)
        output = self.outputs.get(command_string, INVALID_COMMAND)
        if isinstance(output, BaseException):
            raise output
        return output() if callable(output) else output

    def disconnect(self) -> None:
        """Record that the session was closed."""
        self.disconnected = True


class FakeNetwork:
    """Devices by IP address, as seen by the port check, SSHDetect and Netmiko."""

    def __init__(self):
        """Start with no devices."""
        self.devices: dict[str, FakeDevice] = {}
        self.open_ports: dict[str, list[int]] = {}
        # IP address -> (device type found by autodetect, cached 'show version')
        self.types: dict[str, tuple[str | None, str]] = {}
        self.passwords: dict[str, str] = {}
        self.probes: list[tuple[str, str]] = []

    def add(self, ip, device=None, device_type='cisco_ios', version='', ports=(22,)):
        """Add a device and return it."""
        self.devices[ip] = device or FakeDevice()
        self.open_ports[ip] = list(ports)
        self.types[ip] = (device_type, version)
        return self.devices[ip]

    def create_connection(self, address, **_kwargs):
        """Stand in for the TCP port check."""
        ip, port = address
        if port not in self.open_ports.get(ip, []):
            raise ConnectionRefusedError
        return nullcontext()

    def detect(self, host, username, password, **_kwargs):
        """Stand in for Netmiko SSHDetect."""
        self.probes.append((host, username))
        if self.passwords.get(host, password) != password:
            raise NetmikoAuthenticationException('Authentication failed')
        device_type, version = self.types[host]
        if isinstance(device_type, BaseException):
            raise device_type
        return SimpleNamespace(
            autodetect=lambda: device_type, _results_cache={'show version': version}
        )

    def connect(self, host, device_type, password, secret='', **_kwargs):
        """Stand in for the Netmiko ConnectHandler."""
        device = self.devices[host]
        if 23 in self.open_ports[host]:
            # A Telnet login only works with the driver of the device.
            expected_password = self.passwords.get(host, password)
            if device_type != self.types[host][0] or password != expected_password:
                raise NetmikoAuthenticationException('Login failed')
        if device.connect_error:
            raise device.connect_error
        device.secret = secret
        device.device_type = device_type
        return device


@pytest.fixture
def network(monkeypatch):
    """Replace the connections to the devices with a FakeNetwork."""
    fake = FakeNetwork()
    monkeypatch.setattr('nornir_netmiko.connections.netmiko.ConnectHandler', fake.connect)
    monkeypatch.setattr('netdoc_collector.core.scanner.SSHDetect', fake.detect)
    monkeypatch.setattr('netdoc_collector.core.scanner.ConnectHandler', fake.connect)
    monkeypatch.setattr('socket.create_connection', _only_fake_devices(fake))
    # No pause between commands.
    monkeypatch.setattr(
        'netdoc_collector.plugins.base.time', SimpleNamespace(sleep=lambda _seconds: None)
    )
    return fake


def _only_fake_devices(fake):
    """Route the port check to the fake network, and leave the backend connections alone."""
    import socket

    real = socket.create_connection

    def create_connection(address, *args, **kwargs):
        """Open localhost connections for real, fake the others."""
        if address[0] in ('127.0.0.1', 'localhost'):
            return real(address, *args, **kwargs)
        return fake.create_connection(address)

    return create_connection


def hostvars(ip, plugin='netmiko:cisco:ios:ssh', device_type='cisco_ios', **extra):
    """Return the inventory variables of a host, as the backend builds them."""
    return {
        'ansible_host': ip,
        'ansible_port': 22,
        'ansible_user': 'admin',
        'ansible_password': 'Passw0rd!',
        'netdoc_plugin': plugin,
        'netmiko_device_type': device_type,
        **extra,
    }


def write_inventory(path, hosts: dict):
    """Write an inventory file with the given hosts."""
    inventory = {'_meta': {'hostvars': hosts}, 'all': {'hosts': list(hosts)}}
    (path / 'inventory.json').write_text(json.dumps(inventory))


def snapshot_dir(path):
    """Return the only snapshot of a run."""
    [snapshot] = (path / 'output').iterdir()
    return snapshot


def read_meta(path, host):
    """Return the metadata saved for a host."""
    return json.loads((snapshot_dir(path) / f'{host}-meta.json').read_text())
