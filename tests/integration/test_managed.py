"""Managed mode: from the backend job to the backend database."""

import logging
import signal
import threading
import uuid
from types import SimpleNamespace

import pytest
from apps.core.context import set_current_tenant
from apps.core.models import LogRecord, Tenant
from apps.discovery.models import Collector, Credential, DiscoveryJob, RawOutput
from apps.discovery.services import DiscoveryRunService
from apps.inventory.models import CanonicalDevice, Device, Site
from conftest import FakeDevice, snapshot_dir
from device_outputs import IOS_VERSION
from django.contrib.auth import get_user_model
from django.db import connection
from netdoc_sdk.client import NetDocSyncClient
from netdoc_sdk.exceptions import NetDocError
from netmiko.exceptions import NetmikoAuthenticationException, NetmikoTimeoutException
from rest_framework.authtoken.models import Token

from netdoc_collector.core import tasks

pytestmark = pytest.mark.django_db(databases=['default', 'logs'])

PASSWORD = 'D3vicePassw0rd'
STATUS = DiscoveryJob.JobStatusEnum


def ios_device(hostname='router1'):
    # The backend identifies a device by its serial number: each one needs its own.
    version = IOS_VERSION.replace('router1', hostname).replace(
        'TEST0000001', f'SN{hostname.upper()}'
    )
    return FakeDevice({'show version': version})


@pytest.fixture
def backend(live_server, network, run_collector):
    """A tenant with one collector and one known device, router1 at 192.0.2.1."""
    tenant = Tenant.objects.create(name='test-tenant')
    set_current_tenant(tenant)
    users = get_user_model().objects
    admin = users.create_user(username='test-admin', password='x', role='admin', tenant=tenant)
    user = users.create_user(
        username='test-collector', password='x', role='collector', tenant=tenant
    )
    token = Token.objects.create(user=user).key
    credential = Credential.objects.create(label='test', username='admin', password=PASSWORD)
    collector = Collector.objects.create(
        name='collector@test', version='0.0.0', is_active=True, user=user
    )

    def add_device(name, ip, discovery_mode='netmiko:cisco:ios:ssh'):
        return CanonicalDevice.objects.create(
            label=name,
            identifiers={'hostname': name},
            mgmt_address=ip,
            is_discoverable=True,
            credential=credential,
            discovery_mode=discovery_mode,
            site=Site.objects.first(),
            tenant=tenant,
        )

    add_device('router1', '192.0.2.1')

    def create_job(scan=None):
        """Queue a discovery; scan lists the network ranges of the collector."""
        if scan:
            collector.scan_networks = True
            collector.network_ranges = scan
            collector.save()
        run = DiscoveryRunService.create_run(requested_by=admin, tenant=tenant)
        job = DiscoveryJob.objects.unfiltered().get(collector=collector, run=run)
        job.claim_token = uuid.uuid4()
        job.save(update_fields=['claim_token'])
        return SimpleNamespace(run=run, pk=job.pk)

    network.add('192.0.2.1', ios_device())

    return SimpleNamespace(
        url=live_server.url,
        tenant=tenant,
        add_device=add_device,
        create_job=create_job,
        run=lambda url=live_server.url: run_collector('-u', url, '--token', token),
    )


def job_status(job):
    return DiscoveryJob.objects.unfiltered().get(pk=job.pk).status


def test_job_is_collected_and_stored_in_the_backend(backend, network, tmp_path):
    job = backend.create_job()

    assert backend.run() == 0

    assert job_status(job) == STATUS.COMPLETED
    [raw_output] = RawOutput.objects.all()
    assert raw_output.raw_payload['parsed_outputs']['show version'][0]['hostname'] == 'router1'
    assert Device.objects.filter(snapshot=job.run.snapshot).count() == 1
    messages = [record.message for record in LogRecord.objects.all()]
    assert any('Running netmiko command show version' in message for message in messages)
    assert any('Running in managed mode' in message for message in messages)
    assert not any(PASSWORD in message for message in messages)
    assert (snapshot_dir(tmp_path) / 'router1' / 'show-version.raw').is_file()
    assert not (tmp_path / 'inventory.json').exists()


def test_backend_device_type_of_aoscx_is_a_netmiko_platform(backend, network):
    backend.add_device('switch1', '192.0.2.2', 'netmiko:aruba:aoscx:ssh')
    device = network.add('192.0.2.2')
    backend.create_job()

    assert backend.run() == 0

    assert device.device_type == 'aruba_aoscx'


@pytest.mark.parametrize(
    'error',
    [NetmikoAuthenticationException('denied'), NetmikoTimeoutException('timed out')],
    ids=['authentication', 'timeout'],
)
def test_one_failing_device_does_not_fail_the_job(backend, network, error):
    backend.add_device('router2', '192.0.2.2')
    network.add('192.0.2.2', FakeDevice(connect_error=error))
    job = backend.create_job()

    assert backend.run() == 2

    assert job_status(job) == STATUS.COMPLETED
    assert RawOutput.objects.count() == 1


def test_job_is_failed_when_every_device_fails(backend, network):
    network.add('192.0.2.1', FakeDevice(connect_error=NetmikoTimeoutException('timed out')))
    job = backend.create_job()

    assert backend.run() == 2

    assert job_status(job) == STATUS.FAILED
    assert RawOutput.objects.count() == 0
    assert Device.objects.filter(snapshot=job.run.snapshot).count() == 0
    assert LogRecord.objects.filter(message__startswith='Timeout connecting').exists()


def test_inventory_and_scanned_networks_are_both_collected(backend, network):
    network.add('192.0.2.50', ios_device('router50'))
    job = backend.create_job(scan=['192.0.2.50/32'])

    assert backend.run() == 0

    assert job_status(job) == STATUS.COMPLETED
    hostnames = {
        raw.raw_payload['parsed_outputs']['show version'][0]['hostname']
        for raw in RawOutput.objects.all()
    }
    assert hostnames == {'router1', 'router50'}
    assert CanonicalDevice.objects.filter(mgmt_address='192.0.2.50').exists()
    assert Device.objects.filter(snapshot=job.run.snapshot).count() == 2


def test_known_addresses_are_not_scanned(backend, network):
    job = backend.create_job(scan=['192.0.2.1/32'])

    assert backend.run() == 0

    assert job_status(job) == STATUS.COMPLETED
    assert network.probes == []


@pytest.mark.parametrize(
    ('device_type', 'ports', 'version'),
    [
        ('cisco_ios', [], ''),
        ('fake_vendor', [22], ''),
        ('cisco_nxos', [22], 'system image file is: aci-n9000-dk9.14.2.1i.bin'),
    ],
    ids=['unreachable', 'unsupported', 'aci'],
)
def test_unsupported_host_is_not_pushed(backend, network, device_type, ports, version):
    device = network.add('192.0.2.50', device_type=device_type, ports=ports, version=version)
    job = backend.create_job(scan=['192.0.2.50/32'])

    assert backend.run() == 0

    assert job_status(job) == STATUS.COMPLETED
    assert RawOutput.objects.count() == 1
    assert device.commands == []


def test_scanned_host_lost_during_collection_is_counted_as_failed(backend, network, caplog):
    caplog.set_level(logging.INFO)
    device = FakeDevice(
        {'show aaa servers detailed': 'output', 'show aaa servers': OSError('Socket is closed')}
    )
    network.add('192.0.2.50', device)
    backend.create_job(scan=['192.0.2.50/32'])

    assert backend.run() == 2

    assert len(device.commands) == 2
    assert device.disconnected
    assert 'Scan-triggered discovery completed on 0/1 host(s)' in caplog.text


def test_cancellation_on_the_backend_cancels_the_job(backend, network):
    job = backend.create_job()

    def cancel():
        set_current_tenant(backend.tenant)
        DiscoveryRunService.cancel_run(job.run)
        connection.close()
        return IOS_VERSION

    network.add('192.0.2.1', FakeDevice({'show version': cancel}))

    backend.run()

    assert job_status(job) == STATUS.CANCELLED


@pytest.mark.parametrize('signum', [signal.SIGINT, signal.SIGTERM, signal.SIGHUP])
def test_interruption_closes_the_job_as_failed(backend, network, signum):
    job = backend.create_job()

    def interrupt():
        signal.raise_signal(signum)
        return 'output'

    network.add('192.0.2.1', FakeDevice({'show aaa servers detailed': interrupt}))

    with pytest.raises(SystemExit) as exit_info:
        backend.run()

    assert exit_info.value.code == 1
    assert job_status(job) == STATUS.FAILED


def test_job_is_failed_when_a_network_range_cannot_be_scanned(backend):
    """The backend accepts IPv6 ranges, the scanner does not."""
    job = backend.create_job(scan=['2001:db8::/64'])

    assert backend.run() == 5

    assert job_status(job) == STATUS.FAILED


def test_job_is_failed_on_unexpected_error(backend, monkeypatch):
    """The backend allows one open job: a crash must not leave it claimed."""
    job = backend.create_job()

    def crash(*_args):
        raise PermissionError('nope')

    monkeypatch.setattr('netdoc_collector.main.cleanup_old_snapshots', crash)

    with pytest.raises(PermissionError):
        backend.run()

    assert job_status(job) == STATUS.FAILED


def test_empty_log_message_is_accepted_by_the_backend(backend, network):
    """The backend rejects a whole request because of one empty log message."""
    job = backend.create_job()

    def log_nothing():
        logging.warning('')
        return IOS_VERSION

    network.add('192.0.2.1', FakeDevice({'show version': log_nothing}))

    assert backend.run() == 0

    assert job_status(job) == STATUS.COMPLETED
    assert RawOutput.objects.count() == 1


def test_failed_push_aborts_the_run(backend, network, monkeypatch, caplog):
    backend.add_device('router2', '192.0.2.2')
    network.add('192.0.2.2', ios_device('router2'))
    job = backend.create_job()
    pushes = []

    def push(*_args, **kwargs):
        pushes.append(kwargs)
        raise NetDocError('rejected', 400)

    monkeypatch.setattr(NetDocSyncClient, 'discovery_jobs_push_discovered_device', push)
    monkeypatch.setattr('netdoc_collector.main.load_config', lambda _path: {'workers': 1})

    assert backend.run() == 9

    assert len(pushes) == 1
    assert 'Push failed for host' in caplog.text
    assert job_status(job) == STATUS.FAILED


def test_failed_heartbeat_aborts_the_run(backend, network, monkeypatch, caplog):
    job = backend.create_job()
    collecting = threading.Event()
    calls = []

    def heartbeat(*_args, **_kwargs):
        # The first call validates the token, the second one fails during the collection.
        calls.append(None)
        if len(calls) > 1:
            collecting.wait(10)
            raise NetDocError('unreachable')

    def wait_for_the_abort():
        collecting.set()
        assert aborted.wait(10)
        return 'output'

    aborted = threading.Event()
    abort_run = tasks._abort_run

    def abort_and_notify(*args):
        abort_run(*args)
        aborted.set()

    monkeypatch.setattr(NetDocSyncClient, 'collectors_heartbeat', heartbeat)
    monkeypatch.setattr(tasks, '_abort_run', abort_and_notify)
    device = network.add('192.0.2.1', FakeDevice({'show aaa servers detailed': wait_for_the_abort}))

    assert backend.run() == 9

    assert 'Collector heartbeat failed' in caplog.text
    # No further command is sent once the run is aborted.
    assert device.commands == ['show aaa servers detailed']
    assert job_status(job) == STATUS.FAILED


def test_no_job_to_claim(backend):
    assert backend.run() == 0


def test_claim_failure(backend, monkeypatch):
    def claim(*_args):
        raise NetDocError('rejected', 400)

    monkeypatch.setattr(NetDocSyncClient, 'discovery_jobs_claim', claim)

    assert backend.run() == 7


def test_job_that_cannot_be_closed_is_reported(backend, monkeypatch):
    job = backend.create_job()

    def complete(*_args, **_kwargs):
        raise NetDocError('unavailable', 503)

    monkeypatch.setattr(NetDocSyncClient, 'discovery_jobs_complete', complete)

    assert backend.run() == 10

    assert job_status(job) != STATUS.COMPLETED


def test_unreachable_backend(backend):
    assert backend.run(url='http://127.0.0.1:1') == 11
