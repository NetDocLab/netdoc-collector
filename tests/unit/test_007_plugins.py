"""Unit tests for the plugin registry and command lists."""

from threading import Event
from unittest.mock import MagicMock

import pytest

from netdoc_collector.plugins.dispatcher import PLUGIN_REGISTRY, get_plugin

# Verbs that only read from the device.
READ_ONLY_PREFIXES = ('show ', 'display ', 'admin show ', 'ip ', 'hostname')


@pytest.mark.parametrize('plugin', sorted(set(PLUGIN_REGISTRY.values()), key=lambda c: c.__name__))
def test_plugin_runs_each_read_only_command_once(plugin):
    instance = plugin(host_name='sw1', host_data={}, report_path=None)
    commands = []

    def run_netmiko_cmd(_task, _platform, cmd):
        commands.append(cmd)
        return 'output', None

    instance.run_netmiko_cmd = run_netmiko_cmd
    instance.collect(MagicMock())

    assert len(commands) == len(set(commands))
    assert all(cmd.startswith(READ_ONLY_PREFIXES) for cmd in commands)
    assert all(not cmd.startswith('ip ') or ' show' in cmd for cmd in commands)


def test_plugin_runs_no_command_after_cancellation():
    instance = get_plugin('netmiko:linux::ssh', host_name='sw1', host_data={}, report_path=None)
    instance.cancel_event = Event()
    instance.cancel_event.set()
    task = MagicMock()

    with pytest.raises(RuntimeError):
        instance.run_netmiko_cmd(task, 'linux', 'hostname')

    task.run.assert_not_called()
