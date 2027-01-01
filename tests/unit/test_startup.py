"""The command line starts, reads its arguments and configuration, and selects a mode."""

import json
import logging
import subprocess
import sys
from unittest.mock import patch

import pytest
import yaml
from netdoc_sdk.exceptions import NetDocError


def test_help():
    """The package runs as a module."""
    result = subprocess.run(
        [sys.executable, '-m', 'netdoc_collector', '--help'], capture_output=True, text=True
    )

    assert result.returncode == 0
    assert '--network' in result.stdout


def test_unknown_option_is_rejected(run_collector):
    """argparse exits with code 2."""
    with pytest.raises(SystemExit) as exit_info:
        run_collector('--nonsense')

    assert exit_info.value.code == 2


def test_nothing_to_do_without_an_inventory_file(run_collector, tmp_path, caplog):
    """A missing inventory means no hosts, not an error."""
    assert run_collector() == 0

    assert 'Running in stand-alone mode (discovery)' in caplog.text
    assert 'Running collector on 0 device(s)' in caplog.text


def test_invalid_inventory_file(run_collector, tmp_path):
    """An inventory that is not JSON has its own exit code."""
    (tmp_path / 'inventory.json').write_text('{')

    assert run_collector() == 3


def test_neither_inventory_nor_backend(run_collector, tmp_path):
    """With no mode to select the run fails."""
    (tmp_path / 'config.yaml').write_text('inventory: null')

    assert run_collector() == 4


def test_log_file_of_a_previous_run_is_made_private(run_collector, tmp_path):
    """Permissions are fixed on an existing log file."""
    log_file = tmp_path / 'netdoc_collector.log'
    log_file.touch()
    log_file.chmod(0o644)

    run_collector()

    assert log_file.stat().st_mode & 0o777 == 0o600


def test_options_override_the_configuration(run_collector, tmp_path, caplog):
    """Command line options win over the configuration file."""
    (tmp_path / 'custom.yaml').write_text('workers: 5\ninventory: missing.json\nbackend:\n')

    assert run_collector('-c', 'custom.yaml', '-w', '3') == 0

    assert 'Initialising Nornir (num_workers=3)' in caplog.text
    assert 'Inventory file not found: missing.json' in caplog.text


@pytest.fixture
def client_settings(monkeypatch):
    """Capture how the SDK client is built; its first request then fails (exit code 11)."""
    settings = {}

    class Client:
        """SDK client whose first request fails."""

        def __init__(self, **kwargs):
            """Record the arguments."""
            settings.update(kwargs)

        def collectors_heartbeat(self, **_kwargs):
            """Fail, to stop the run here."""
            raise NetDocError('stop here')

    monkeypatch.setattr('netdoc_collector.main.NetDocSyncClient', Client)
    return settings


BACKEND = {'url': 'https://config.example', 'token': 'config', 'timeout': 7, 'insecure': True}


def test_backend_settings_from_the_configuration(run_collector, tmp_path, client_settings):
    """The backend section configures the client."""
    (tmp_path / 'config.yaml').write_text(yaml.dump({'backend': BACKEND}))

    assert run_collector() == 11

    assert client_settings == {
        'base_url': 'https://config.example',
        'token': 'config',
        'timeout': 7,
        'verify': False,
    }


def test_backend_options_override_the_configuration(run_collector, tmp_path, client_settings):
    """Command line options win over the backend section."""
    (tmp_path / 'config.yaml').write_text(yaml.dump({'backend': BACKEND}))

    assert run_collector('-u', 'https://cli.example', '--token', 'cli', '-T', '9') == 11

    assert client_settings == {
        'base_url': 'https://cli.example',
        'token': 'cli',
        'timeout': 9,
        'verify': False,
    }


def test_token_from_the_environment_wins(run_collector, monkeypatch, client_settings):
    """NETDOC_TOKEN wins over --token."""
    monkeypatch.setenv('NETDOC_TOKEN', 'environment')

    assert run_collector('--token', 'cli') == 11

    assert client_settings == {
        'base_url': 'http://localhost:8000',
        'token': 'environment',
        'timeout': 300,
        'verify': True,
    }


def test_insecure_option(run_collector, client_settings):
    """--insecure disables certificate verification."""
    assert run_collector('--token', 'cli', '--insecure') == 11

    assert client_settings['verify'] is False


@pytest.mark.parametrize('network', ['192.0.2.0/33', 'nonsense', '2001:db8::/64'])
def test_invalid_network_is_rejected(run_collector, tmp_path, network):
    """Only IPv4 networks can be scanned."""
    (tmp_path / 'secrets.yaml').write_text('credentials: [{username: a, password: b}]')

    assert run_collector('-n', network) == 5


def test_scan_needs_credentials(run_collector):
    """A scan without credentials does not start."""
    assert run_collector('-n', '192.0.2.0/24') == 6


@pytest.mark.parametrize('plugin', [None, 'netmiko:unknown::ssh'])
def test_host_without_a_known_plugin_is_reported(run_collector, tmp_path, plugin):
    """A host that cannot be collected still has its metadata."""
    hostvars = {'netdoc_plugin': plugin} if plugin else {}
    (tmp_path / 'inventory.json').write_text(json.dumps({'_meta': {'hostvars': {'sw1': hostvars}}}))

    assert run_collector() == 2

    [meta] = tmp_path.rglob('sw1-meta.json')
    assert json.loads(meta.read_text())['raw_payload'] is None


@pytest.mark.parametrize(('options', 'shown'), [((), False), (('--debug',), True)])
def test_http_requests_are_logged_only_when_debugging(run_collector, options, shown):
    """The requests of the HTTP client stay out of the default output."""
    run_collector(*options)

    assert logging.getLogger('httpx2').isEnabledFor(logging.INFO) is shown


@pytest.mark.parametrize(
    ('changes', 'expected'),
    [
        ({'ansible_password': None}, 'missing ansible_password'),
        ({'netdoc_plugin': None}, 'missing netdoc_plugin'),
        ({'netdoc_plugin': 'netmiko:unknown::ssh'}, 'unknown netdoc_plugin'),
        ({'netdoc_plugin': 'netmiko:cisco:ios:telnet'}, 'does not match the transport'),
        ({'netmiko_device_type': 'cisco_ios_telnet'}, 'does not match the transport'),
    ],
)
def test_invalid_host_is_skipped_before_connecting(
    run_collector, tmp_path, caplog, changes, expected
):
    """The problem is named, no connection is tried and no secret is logged."""
    hostvars = {
        'ansible_host': '192.0.2.1',
        'ansible_user': 'admin',
        'ansible_password': 'Passw0rd!',
        'netdoc_plugin': 'netmiko:cisco:ios:ssh',
        'netmiko_device_type': 'cisco_ios',
        **changes,
    }
    (tmp_path / 'inventory.json').write_text(json.dumps({'_meta': {'hostvars': {'sw1': hostvars}}}))

    with patch('nornir_netmiko.connections.netmiko.ConnectHandler') as connect:
        assert run_collector() == 2

    connect.assert_not_called()
    assert expected in caplog.text
    assert 'Passw0rd!' not in caplog.text
