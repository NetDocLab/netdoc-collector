"""Every registered plugin can be loaded and only reads from the device."""

from unittest.mock import MagicMock

import pytest

from netdoc_collector.plugins.base import BasePlugin
from netdoc_collector.plugins.dispatcher import PLUGIN_REGISTRY, get_plugin


@pytest.mark.parametrize('name', PLUGIN_REGISTRY)
def test_registered_plugin_is_loaded(name):
    """Each registry entry builds a plugin."""
    plugin = get_plugin(name, host_name='sw1', host_data={}, report_path=None, cmd_timeout=1)

    assert isinstance(plugin, BasePlugin)


def test_unknown_plugin():
    """An unknown identifier is rejected."""
    with pytest.raises(ValueError, match='No plugin registered'):
        get_plugin(
            'netmiko:unknown::ssh', host_name='sw1', host_data={}, report_path=None, cmd_timeout=1
        )


# Verbs that only read from the device.
READ_ONLY_PREFIXES = ('show ', 'display ', 'admin show ', 'ip ', 'hostname')


@pytest.mark.parametrize('name', PLUGIN_REGISTRY)
def test_plugin_runs_each_read_only_command_once(name):
    """No command changes the device or is repeated."""
    plugin = get_plugin(name, host_name='sw1', host_data={}, report_path=None, cmd_timeout=1)
    commands = []

    def run_netmiko_cmd(_task, _platform, command):
        """Record the command instead of sending it."""
        commands.append(command)
        return 'output', None

    plugin.run_netmiko_cmd = run_netmiko_cmd

    payload = plugin.collect(MagicMock())

    assert set(payload['raw_outputs']) == set(commands)
    assert len(commands) == len(set(commands))
    assert all(command.startswith(READ_ONLY_PREFIXES) for command in commands)
    assert all(' show' in command for command in commands if command.startswith('ip '))
