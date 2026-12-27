"""Unit tests for the plugin registry and command lists."""

from threading import Event
from unittest.mock import MagicMock

import pytest

from netdoc_collector.plugins.base import BasePlugin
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


# (plugin, command listing the VRFs, its output, a command run for that VRF)
VRF_OUTPUTS = [
    (
        'netmiko:cisco:xr:ssh',
        'cisco_xr',
        'show vrf all detail',
        'VRF red; RD 1:1; VPN ID not set\nVRF mode: Regular\nDescription not set\n',
        'show route vrf red',
    ),
    (
        'netmiko:huawei:vrp:ssh',
        'huawei_vrp',
        'display ip vpn-instance',
        ' Total VPN-Instances configured : 1\n\n'
        '  VPN-Instance Name               RD                    Address-family\n'
        '  red                             1:1                   IPv4\n',
        'display ip routing-table vpn-instance red verbose',
    ),
    (
        'netmiko:linux::ssh',
        'linux',
        'ip vrf show',
        'Name              Table\n-----------------------\nred               10\n',
        'ip route show vrf red',
    ),
    (
        'netmiko:linux::ssh',
        'linux',
        'ip vrf show',
        'Name              Table\n-----------------------\nred;reboot        10\n',
        None,
    ),
]


@pytest.mark.parametrize(('plugin', 'platform', 'listing', 'output', 'expected'), VRF_OUTPUTS)
def test_plugin_collects_each_vrf(plugin, platform, listing, output, expected):
    instance = get_plugin(plugin, host_name='sw1', host_data={}, report_path=None)
    commands = []

    def run_netmiko_cmd(_task, _platform, cmd):
        commands.append(cmd)
        raw = output if cmd == listing else 'output'
        return raw, BasePlugin.parse_netmiko_output(raw, platform, cmd) if cmd == listing else None

    instance.run_netmiko_cmd = run_netmiko_cmd
    instance.collect(MagicMock())

    if expected:
        assert expected in commands
    assert not any('reboot' in cmd for cmd in commands)


def test_plugin_runs_no_command_after_cancellation():
    instance = get_plugin('netmiko:linux::ssh', host_name='sw1', host_data={}, report_path=None)
    instance.cancel_event = Event()
    instance.cancel_event.set()
    task = MagicMock()

    with pytest.raises(RuntimeError):
        instance.run_netmiko_cmd(task, 'linux', 'hostname')

    task.run.assert_not_called()
