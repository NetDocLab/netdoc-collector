"""Scanner mode: from the networks to scan to the inventory file."""

import ipaddress
import json
from threading import Event

import pytest
from conftest import FakeDevice, hostvars, read_meta, write_inventory
from device_outputs import IOS_VERSION
from netmiko.exceptions import NetmikoTimeoutException

from netdoc_collector.core.scanner import NetworkScanner

EMPTY_INVENTORY = {'_meta': {'hostvars': {}}, 'all': {'hosts': []}}


def write_secrets(path, *credentials):
    """Write a secrets file, with one default credential."""
    credentials = credentials or ({'id': 'main', 'username': 'admin', 'password': 'Passw0rd!'},)
    (path / 'secrets.yaml').write_text(json.dumps({'credentials': list(credentials)}))


def read_inventory(path):
    """Return the inventory file content."""
    return json.loads((path / 'inventory.json').read_text())


def test_device_is_found_saved_and_then_collected(run_collector, network, tmp_path):
    """A scanned device can be collected from the saved inventory."""
    network.add('192.0.2.1', FakeDevice({'show version': IOS_VERSION}))
    write_secrets(
        tmp_path,
        {'id': 'main', 'username': 'admin', 'password': 'Passw0rd!', 'secret': 'enable'},
    )

    assert run_collector('-n', '192.0.2.1/32') == 0

    assert read_inventory(tmp_path) == {
        '_meta': {
            'hostvars': {
                '192.0.2.1': hostvars(
                    '192.0.2.1',
                    netdoc_credential_id='main',
                    ansible_become='yes',
                    ansible_become_password='enable',
                )
            }
        },
        'all': {'hosts': ['192.0.2.1']},
    }
    assert not (tmp_path / 'output').exists()
    assert (tmp_path / 'inventory.json').stat().st_mode & 0o777 == 0o600

    assert run_collector() == 0

    meta = read_meta(tmp_path, '192.0.2.1')
    assert meta['credential'] == 'main'
    assert meta['canonical_device'] is None
    assert meta['raw_payload']['parsed_outputs']['show version']


@pytest.mark.parametrize(
    ('plugin', 'device_type', 'version'),
    [
        pytest.param('netmiko:cisco:ios:telnet', 'cisco_ios_telnet', IOS_VERSION, id='ios'),
        pytest.param(
            'netmiko:hp:procurve:telnet',
            'hp_procurve_telnet',
            'Image stamp:    /sw/code/build/lakes\n                WB.16.10.0009\n',
            id='procurve',
        ),
    ],
)
def test_telnet_only_device_is_added_as_telnet(
    run_collector, network, tmp_path, plugin, device_type, version
):
    """With SSH closed, Cisco IOS and ProCurve are found over Telnet."""
    device = network.add(
        '192.0.2.1',
        FakeDevice({'show version': version}),
        device_type=device_type,
        ports=[23],
    )
    write_secrets(tmp_path)

    assert run_collector('-n', '192.0.2.1/32') == 0

    assert read_inventory(tmp_path)['_meta']['hostvars']['192.0.2.1'] == hostvars(
        '192.0.2.1', plugin, device_type, ansible_port=23, netdoc_credential_id='main'
    )
    assert network.probes == []
    assert device.disconnected

    assert run_collector() == 0

    assert read_meta(tmp_path, '192.0.2.1')['raw_payload']['raw_outputs']['show version']


def test_telnet_output_of_another_platform_is_rejected(run_collector, network, tmp_path):
    """A successful login is not enough to identify a platform."""
    network.add(
        '192.0.2.1',
        FakeDevice({'show version': 'Cisco IOS XR Software, Version 7.3.2\n'}),
        device_type='cisco_ios_telnet',
        ports=[23],
    )
    write_secrets(tmp_path)

    assert run_collector('-n', '192.0.2.1/32') == 0

    assert read_inventory(tmp_path) == EMPTY_INVENTORY


def test_ssh_is_preferred_to_telnet(run_collector, network, tmp_path):
    """Telnet is never used when the SSH port is open."""
    network.add('192.0.2.1', ports=[22, 23])
    network.passwords = {'192.0.2.1': 'other'}
    write_secrets(tmp_path)

    assert run_collector('-n', '192.0.2.1/32') == 0

    # A rejected SSH login does not fall back to Telnet.
    assert read_inventory(tmp_path) == EMPTY_INVENTORY
    assert len(network.probes) == 1
    assert not network.devices['192.0.2.1'].commands


@pytest.mark.parametrize(
    ('device_type', 'ports'),
    [
        pytest.param('cisco_ios', [], id='unreachable'),
        pytest.param('cisco_ios', [80, 443], id='no-ssh-nor-telnet'),
        pytest.param('fake_vendor', [23], id='unsupported-over-telnet'),
        pytest.param('fake_vendor', [22], id='unsupported'),
        pytest.param(None, [22], id='not-detected'),
    ],
)
def test_unsupported_host_is_not_saved(run_collector, network, tmp_path, device_type, ports):
    """Hosts that cannot be identified stay out of the inventory."""
    network.add('192.0.2.1', device_type=device_type, ports=ports)
    write_secrets(tmp_path)

    assert run_collector('-n', '192.0.2.1/32') == 0

    assert read_inventory(tmp_path) == EMPTY_INVENTORY


@pytest.mark.parametrize(
    ('image_lines', 'aci'),
    [
        pytest.param(
            '  kickstart image file is: /bootflash/aci-n9000-dk9.14.2.1i.bin\n'
            '  system image file is: /bootflash/auto-s',
            True,
            id='aci-leaf',
        ),
        pytest.param(
            '  kickstart image file is: /bootflash/aci-n9000-dk9.16.1.3f-cs_64.bin',
            True,
            id='aci-spine',
        ),
        pytest.param(
            '\tNXOS image file name is: bootflash:///ACI-N9000-dk9.16.1.3f.bin\r\n',
            True,
            id='case-and-whitespace',
        ),
        pytest.param('  system image file is: aci-n9000-dk9.14.2.1i.bin', True, id='bare-name'),
        pytest.param('  NXOS image file is: bootflash:///nxos.7.0.3.I7.3.bin', False, id='nxos'),
        pytest.param(
            '  NXOS image file is: bootflash:///n9000-dk9.6.1.2.I3.4.bin', False, id='n9000'
        ),
        pytest.param(
            '  kickstart image file is: bootflash:///n7000-s2-kickstart.6.2.16.bin\n'
            '  system image file is: bootflash:///n7000-s2-dk9.6.2.16.bin',
            False,
            id='legacy-kickstart',
        ),
        pytest.param(
            '  Device name: aci-n9000-leaf\n  NXOS image file is: bootflash:///nxos.7.0.3.I7.3.bin',
            False,
            id='aci-in-hostname-only',
        ),
        pytest.param('', False, id='missing-version-output'),
    ],
)
def test_aci_switches_are_skipped(run_collector, network, tmp_path, caplog, image_lines, aci):
    """ACI images are told apart from plain NX-OS."""
    version = 'Cisco Nexus Operating System (NX-OS) Software\n' + image_lines
    network.add('192.0.2.1', device_type='cisco_nxos', version=version)
    write_secrets(tmp_path)

    assert run_collector('-n', '192.0.2.1/32') == 0

    assert read_inventory(tmp_path)['all']['hosts'] == ([] if aci else ['192.0.2.1'])
    assert ('unsupported device type cisco_aci' in caplog.text) is aci
    assert len(network.probes) == 1


def test_credentials_are_tried_until_one_works(run_collector, network, tmp_path, caplog):
    """Rejected and incomplete credentials are skipped."""
    network.add('192.0.2.1')
    network.add('192.0.2.2')
    network.passwords = {'192.0.2.1': 'S3cond', '192.0.2.2': 'other'}
    write_secrets(
        tmp_path,
        {'id': 'incomplete', 'username': 'admin'},
        {'id': 'first', 'label': 'First', 'username': 'first', 'password': 'F1rst'},
        {'id': 'second', 'username': 'second', 'password': 'S3cond'},
    )

    assert run_collector('-n', '192.0.2.1/32', '-n', '192.0.2.2/32') == 0

    hosts = read_inventory(tmp_path)['_meta']['hostvars']
    assert list(hosts) == ['192.0.2.1']
    assert hosts['192.0.2.1']['netdoc_credential_id'] == 'second'
    assert 'Credential First rejected for 192.0.2.1' in caplog.text
    assert 'F1rst' not in caplog.text and 'S3cond' not in caplog.text


def test_one_failing_host_does_not_stop_the_scan(run_collector, network, tmp_path):
    """An error on one host leaves the others in the result."""
    network.add('192.0.2.1', device_type=NetmikoTimeoutException('timed out'))
    network.add('192.0.2.2')
    write_secrets(tmp_path)

    assert run_collector('-n', '192.0.2.0/30') == 0

    assert read_inventory(tmp_path)['all']['hosts'] == ['192.0.2.2']


def test_scan_is_merged_into_the_inventory(run_collector, network, tmp_path):
    """A scan keeps the hosts and groups already there."""
    write_inventory(tmp_path, {'manual': hostvars('198.51.100.1')})
    inventory = read_inventory(tmp_path) | {'lab': {'hosts': ['manual']}}
    (tmp_path / 'inventory.json').write_text(json.dumps(inventory))
    (tmp_path / 'inventory.json').chmod(0o644)
    network.add('192.0.2.1')
    write_secrets(tmp_path)

    assert run_collector('-n', '192.0.2.1/32') == 0

    merged = read_inventory(tmp_path)
    assert merged['all']['hosts'] == ['192.0.2.1', 'manual']
    assert merged['lab'] == {'hosts': ['manual']}
    assert (tmp_path / 'inventory.json').stat().st_mode & 0o777 == 0o600


def test_invalid_inventory_is_kept_before_a_scan_replaces_it(run_collector, network, tmp_path):
    """A broken inventory is renamed, not lost."""
    (tmp_path / 'inventory.json').write_text('{"hand-edited": ')
    write_secrets(tmp_path)

    assert run_collector('-n', '192.0.2.1/32') == 0

    backup = tmp_path / 'inventory.json.invalid'
    assert backup.read_text() == '{"hand-edited": '
    assert backup.stat().st_mode & 0o777 == 0o600
    assert read_inventory(tmp_path) == EMPTY_INVENTORY
    assert (tmp_path / 'inventory.json').stat().st_mode & 0o777 == 0o600


def test_cancelled_scan_probes_no_host(network):
    """A cancelled scan opens no session."""
    network.add('192.0.2.1')
    cancel_event = Event()
    cancel_event.set()
    scanner = NetworkScanner(
        cancel_event=cancel_event,
        cmd_timeout=1,
        concurrency=1,
        credentials=[{'username': 'admin', 'password': 'Passw0rd!'}],
        networks=[ipaddress.IPv4Network('192.0.2.1/32')],
        ports=[22],
        report_path=None,
        timeout=1,
    )

    assert scanner.scan() == []
    assert network.probes == []
