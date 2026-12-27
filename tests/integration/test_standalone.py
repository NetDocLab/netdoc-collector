"""Stand-alone mode: from the inventory file to the files on disk."""

import json
import logging
import signal

import pytest
from conftest import FakeDevice, hostvars, read_meta, snapshot_dir, write_inventory
from device_outputs import IOS_VERSION, LINUX_VRF, PLATFORMS
from netmiko.exceptions import (
    NetmikoAuthenticationException,
    NetmikoTimeoutException,
    ReadTimeout,
)

from netdoc_collector.plugins.dispatcher import PLUGIN_REGISTRY

META_KEYS = {
    'name',
    'username',
    'discovery_address',
    'discovery_mode',
    'canonical_device',
    'credential',
    'raw_payload',
    'logs',
}
LOG_KEYS = {
    'level',
    'message',
    'module',
    'func_name',
    'line_no',
    'process',
    'thread_name',
    'exception_type',
}
READ_ONLY_PREFIXES = ('show ', 'display ', 'admin show ', 'ip ', 'hostname')


def mode(path) -> int:
    """Return the permission bits of a file."""
    return path.stat().st_mode & 0o777


@pytest.mark.parametrize('plugin', sorted(PLUGIN_REGISTRY))
def test_platform_is_collected_parsed_and_saved(run_collector, network, tmp_path, plugin):
    """Every plugin produces parsed data and private files."""
    device_type, command, output, vrf_command = PLATFORMS[plugin]
    device = network.add('192.0.2.1', FakeDevice({command: output}))
    write_inventory(
        tmp_path,
        {
            'sw1': hostvars(
                '192.0.2.1',
                plugin,
                device_type,
                netdoc_id='device-id',
                netdoc_credential_id='credential-id',
            )
        },
    )

    assert run_collector() == 0

    meta = read_meta(tmp_path, 'sw1')
    assert set(meta) == META_KEYS
    assert meta | {'raw_payload': None, 'logs': []} == {
        'name': 'sw1',
        'username': 'admin',
        'discovery_address': '192.0.2.1',
        'discovery_mode': plugin,
        'canonical_device': 'device-id',
        'credential': 'credential-id',
        'raw_payload': None,
        'logs': [],
    }
    assert set(meta['raw_payload']) == {'raw_outputs', 'parsed_outputs'}
    assert meta['raw_payload']['raw_outputs'][command] == output
    assert meta['raw_payload']['parsed_outputs'][command]
    assert meta['logs'] and all(set(log) == LOG_KEYS for log in meta['logs'])

    assert len(device.commands) == len(set(device.commands))
    assert all(cmd.startswith(READ_ONLY_PREFIXES) for cmd in device.commands)
    assert all(' show' in cmd for cmd in device.commands if cmd.startswith('ip '))
    assert vrf_command is None or vrf_command in device.commands
    assert device.disconnected

    files = snapshot_dir(tmp_path) / 'sw1'
    stem = command.replace(' ', '-')
    assert (files / f'{stem}.raw').read_text() == output
    assert json.loads((files / f'{stem}.json').read_text())
    assert mode(files) == 0o700
    assert mode(files / f'{stem}.raw') == 0o600
    assert mode(snapshot_dir(tmp_path) / 'sw1-meta.json') == 0o600
    assert mode(tmp_path / 'netdoc_collector.log') == 0o600


def test_vrf_name_with_unexpected_characters_is_not_sent(run_collector, network, tmp_path):
    """A device cannot inject commands through a VRF name."""
    listing = LINUX_VRF.replace('red ', 'red;reboot')
    device = network.add('192.0.2.1', FakeDevice({'ip vrf show': listing}))
    write_inventory(tmp_path, {'srv': hostvars('192.0.2.1', 'netmiko:linux::ssh', 'linux')})

    assert run_collector() == 0

    assert not any('reboot' in cmd for cmd in device.commands)


def test_unparsable_output_is_kept_raw(run_collector, network, tmp_path):
    """Output without a match is saved as is."""
    network.add('192.0.2.1', FakeDevice({'show vrf': 'something unexpected'}))
    write_inventory(tmp_path, {'sw1': hostvars('192.0.2.1')})

    assert run_collector() == 0

    payload = read_meta(tmp_path, 'sw1')['raw_payload']
    assert payload['raw_outputs']['show vrf'] == 'something unexpected'
    assert payload['parsed_outputs'] == {}


@pytest.mark.parametrize(
    'broken',
    [
        pytest.param(
            FakeDevice(connect_error=NetmikoAuthenticationException('denied')), id='authentication'
        ),
        pytest.param(
            FakeDevice(connect_error=NetmikoTimeoutException('timed out')), id='connect-timeout'
        ),
        pytest.param(
            FakeDevice(
                {
                    'show aaa servers detailed': 'output',
                    'show aaa servers': ReadTimeout('timed out'),
                }
            ),
            id='command-timeout',
        ),
        pytest.param(FakeDevice(enable_error=ReadTimeout('session lost')), id='enable-timeout'),
    ],
)
def test_one_failing_device_does_not_stop_the_others(run_collector, network, tmp_path, broken):
    """A host failure is isolated and reported."""
    network.add('192.0.2.1', broken)
    network.add('192.0.2.2', FakeDevice({'show version': IOS_VERSION}))
    write_inventory(
        tmp_path,
        {
            'broken': hostvars('192.0.2.1', ansible_become='yes', ansible_become_password='enable'),
            'good': hostvars('192.0.2.2'),
        },
    )

    assert run_collector() == 2

    assert read_meta(tmp_path, 'broken')['raw_payload'] is None
    assert read_meta(tmp_path, 'good')['raw_payload']['parsed_outputs']['show version']


def test_session_lost_after_some_commands_fails_the_host(run_collector, network, tmp_path):
    """The enable check runs before each command, outside the Nornir subtask."""

    class Lost(FakeDevice):
        """A device whose session drops after the first command."""

        def check_enable_mode(self):
            """Fail once a command has run."""
            if self.commands:
                raise ReadTimeout('session lost')
            return True

    network.add('192.0.2.1', Lost())
    write_inventory(
        tmp_path,
        {'sw1': hostvars('192.0.2.1', ansible_become='yes', ansible_become_password='enable')},
    )

    assert run_collector() == 2

    meta = read_meta(tmp_path, 'sw1')
    assert meta['raw_payload'] is None
    assert any('Stopping collection' in log['message'] for log in meta['logs'])


@pytest.mark.parametrize(
    ('name', 'exit_code'),
    # Nornir cannot run a host with an empty name: it fails, and is still reported.
    [('../../escape', 0), ('/tmp/escape', 0), ('a\\b', 0), ('..', 0), ('.', 0), ('', 2)],
)
def test_host_name_cannot_leave_the_snapshot(run_collector, network, tmp_path, name, exit_code):
    """Host names are never used as paths."""
    network.add('192.0.2.1', FakeDevice({'show version': IOS_VERSION}))
    write_inventory(tmp_path, {name: hostvars('192.0.2.1')})

    assert run_collector() == exit_code

    snapshot = snapshot_dir(tmp_path)
    metas = list(tmp_path.rglob('*-meta.json'))
    assert [meta.parent for meta in metas] == [snapshot]


@pytest.mark.parametrize(
    'content',
    [
        '[{"ansible_password": "s3cret"}]',
        '{"ansible_password": "s3cret"}',
        '{"_meta": {"hostvars": {"sw1": "s3cret"}}}',
    ],
)
def test_inventory_with_a_wrong_structure_is_not_logged(run_collector, tmp_path, caplog, content):
    """The content of a bad inventory is not printed."""
    (tmp_path / 'inventory.json').write_text(content)

    assert run_collector() == 12

    assert 's3cret' not in caplog.text


def test_secrets_stay_out_of_logs_and_metadata(run_collector, network, tmp_path, caplog, capsys):
    """Passwords are never logged or saved with the results."""
    caplog.set_level(logging.DEBUG)
    network.add('192.0.2.1', FakeDevice({'show running-config': 'enable secret C0nfigSecret'}))
    network.add('192.0.2.2', FakeDevice(connect_error=NetmikoAuthenticationException('denied')))
    secret = {'ansible_become': 'yes', 'ansible_become_password': 'En4bleSecret'}
    write_inventory(
        tmp_path,
        {'sw1': hostvars('192.0.2.1', **secret), 'sw2': hostvars('192.0.2.2', **secret)},
    )

    assert run_collector('--debug') == 2

    output = capsys.readouterr()
    logs = caplog.text + output.out + output.err
    metas = ''.join(meta.read_text() for meta in tmp_path.rglob('*-meta.json'))
    for password in ('Passw0rd!', 'En4bleSecret'):
        assert password not in logs + metas
    assert 'C0nfigSecret' not in logs
    # The configuration is collected data: it is expected in the snapshot.
    assert 'C0nfigSecret' in metas


def test_old_snapshots_are_removed(run_collector, network, tmp_path):
    """Only the latest snapshots are kept."""
    for name in ('20200101-000000', '20200102-000000', 'keep-me'):
        (tmp_path / 'output' / name).mkdir(parents=True)
    network.add('192.0.2.1', FakeDevice({'show version': IOS_VERSION}))
    write_inventory(tmp_path, {'sw1': hostvars('192.0.2.1')})

    assert run_collector('--retention', '2') == 0

    names = sorted(path.name for path in (tmp_path / 'output').iterdir())
    assert len(names) == 3
    assert names[0] == '20200102-000000' and names[-1] == 'keep-me'


def test_interruption_stops_the_collection(run_collector, network, tmp_path):
    """SIGINT ends a stand-alone run."""

    def interrupt():
        """Send SIGINT while the device is answering."""
        signal.raise_signal(signal.SIGINT)
        return 'output'

    network.add('192.0.2.1', FakeDevice({'show aaa servers detailed': interrupt}))
    write_inventory(tmp_path, {'sw1': hostvars('192.0.2.1')})

    with pytest.raises(SystemExit) as exit_info:
        run_collector()

    assert exit_info.value.code == 1
