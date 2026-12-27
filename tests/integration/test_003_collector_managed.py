"""Unit tests for NetworkScanner (stand alone)."""

import logging
import os
import uuid
from threading import Event
from unittest.mock import patch

import pytest
from apps.core.context import set_current_tenant
from apps.core.models import LogRecord, Tenant
from apps.discovery.models import Collector, Credential, DiscoveryJob, RawOutput
from apps.discovery.services import DiscoveryRunService
from apps.inventory.models import CanonicalDevice, Device, Site
from conftest import FailingVendorPlugin, FakeVendorPlugin, _workdir
from django.contrib.auth import get_user_model
from django.db import connection
from netdoc_sdk.client import NetDocSyncClient
from netdoc_sdk.exceptions import NetDocError
from nornir.core.plugins.inventory import InventoryPluginRegister
from rest_framework.authtoken.models import Token

from netdoc_collector.core.ansible_inventory import NetDocAnsibleInventory
from netdoc_collector.core.scanner import NetworkScanner
from netdoc_collector.main import main as netdoc_collector_main


@pytest.mark.django_db(databases=['default', 'logs'])
class TestCollectorManaged:
    """Managed collector."""

    @pytest.fixture(autouse=True)
    def setup(self, live_server, scanner, tmp_path):
        InventoryPluginRegister.register('NetDocAnsibleInventory', NetDocAnsibleInventory)

        admin_username = 'conftest-admin'
        admin_password = 'af7fbd06acd9a4923f63edad362dc774'
        collector_username = 'conftest-collector'
        collector_password = '986629a7ca89202a3ef2ae1dd9d5fb37'

        # Create tenant
        tenant = Tenant.objects.create(name='conftest-tenant')
        set_current_tenant(tenant)

        # Create collector user
        User = get_user_model()
        admin_user = User.objects.create_user(
            username=admin_username,
            password=admin_password,
            role='admin',
            tenant=tenant,
        )
        collector_user = User.objects.create_user(
            username=collector_username,
            password=collector_password,
            role='collector',
            tenant=tenant,
        )
        token, _ = Token.objects.get_or_create(user=collector_user)

        # Create site
        site = Site.objects.all().first()
        assert site is not None

        # Create credential
        credential = Credential.objects.create(
            label='Conftest Credential', username='admin', password='admin'
        )

        # Create and enable collector
        collector = Collector.objects.create(
            name='collector@conftest',
            version='0.0.0',
            is_active=True,
            user=collector_user,
        )

        # Create canonical device
        CanonicalDevice.objects.create(
            label='router1.example.com',
            identifiers={'hostname': 'router1'},
            is_discoverable=True,
            credential=credential,
            discovery_mode='netmiko:cisco:ios:ssh',
            site=site,
            tenant=tenant,
        )

        # Create run
        run = DiscoveryRunService.create_run(requested_by=admin_user, tenant=tenant)
        snapshot = run.snapshot
        job = DiscoveryJob.objects.unfiltered().get(collector=collector, run=run)
        self.SNAPSHOT = snapshot
        claim_token = uuid.uuid4()
        job.claim_token = claim_token
        job.save(update_fields=['claim_token'])

        self.TOKEN = token.key
        self.URL = live_server.url
        self.COLLECTOR = collector
        self.JOB = job
        self.RUN = run
        self.TENANT = tenant

    @patch('netdoc_collector.core.tasks.get_plugin')
    def test_collector(self, mock_get_plugin, tmp_path, caplog, monkeypatch):
        caplog.set_level(logging.INFO)
        _workdir(tmp_path, dump_config=False, dump_inventory=False, dump_secrets=False)
        output_dir = tmp_path / 'output'

        # Mock result
        mock_get_plugin.side_effect = lambda **kwargs: FakeVendorPlugin(**kwargs)

        monkeypatch.chdir(tmp_path)
        with patch(
            'sys.argv',
            [
                'collector',
                '-o',
                str(output_dir),
                '-u',
                self.URL,
                '--token',
                self.TOKEN,
            ],
        ):
            result = netdoc_collector_main()
        # Check result
        assert result == 0, caplog.text

        # Check inventory
        assert not os.path.isfile(tmp_path / 'inventory.json')

        # Check output
        assert os.path.isdir(tmp_path / 'output')
        directories = [p for p in (tmp_path / 'output').iterdir() if p.is_dir()]
        assert len(directories) == 1
        assert os.path.isdir(directories[0] / 'router1.example.com')
        assert os.path.isfile(directories[0] / 'router1.example.com' / 'show-version.raw')

        # Check database
        raw_outputs = RawOutput.objects.all()
        assert len(raw_outputs) == 1
        devices = Device.objects.filter(snapshot=self.SNAPSHOT)
        assert len(devices) == 1
        logs = LogRecord.objects.all()
        assert len(logs) > 10

    @patch('netdoc_collector.core.tasks.get_plugin')
    def test_collector_fail(self, mock_get_plugin, tmp_path, caplog, monkeypatch):
        caplog.set_level(logging.INFO)
        _workdir(tmp_path, dump_config=False, dump_inventory=False, dump_secrets=False)
        output_dir = tmp_path / 'output'

        # Mock result
        mock_get_plugin.side_effect = lambda **kwargs: FailingVendorPlugin(**kwargs)

        monkeypatch.chdir(tmp_path)
        with patch(
            'sys.argv',
            [
                'collector',
                '-o',
                str(output_dir),
                '-u',
                self.URL,
                '--token',
                self.TOKEN,
            ],
        ):
            result = netdoc_collector_main()
        # Check result
        assert result == 2, caplog.text

        # Check inventory
        assert not os.path.isfile(tmp_path / 'inventory.json')

        # Check output
        assert os.path.isdir(tmp_path / 'output')
        directories = [p for p in (tmp_path / 'output').iterdir() if p.is_dir()]
        assert len(directories) == 1
        assert os.path.isdir(directories[0] / 'router1.example.com')

        # Check database
        raw_outputs = RawOutput.objects.all()
        assert len(raw_outputs) == 0
        devices = Device.objects.filter(snapshot=self.SNAPSHOT)
        assert len(devices) == 0

        logs = LogRecord.objects.all()
        assert len(logs) > 10

    def _run_collector(self, monkeypatch, tmp_path) -> int:
        monkeypatch.chdir(tmp_path)
        argv = ['collector', '-o', str(tmp_path / 'output'), '-u', self.URL, '--token', self.TOKEN]
        with patch('sys.argv', argv):
            return netdoc_collector_main()

    @patch('netdoc_collector.core.tasks.get_plugin')
    def test_collector_cancelled(self, mock_get_plugin, tmp_path, monkeypatch):
        run, tenant = self.RUN, self.TENANT

        class CancelingPlugin(FakeVendorPlugin):
            """The run is cancelled on the backend while the device is being collected."""

            def collect(self, task) -> dict:
                set_current_tenant(tenant)
                DiscoveryRunService.cancel_run(run)
                connection.close()
                return super().collect(task)

        mock_get_plugin.side_effect = lambda **kwargs: CancelingPlugin(**kwargs)

        self._run_collector(monkeypatch, tmp_path)

        job = DiscoveryJob.objects.unfiltered().get(pk=self.JOB.pk)
        assert job.status == DiscoveryJob.JobStatusEnum.CANCELLED

    @patch('netdoc_collector.core.tasks.get_plugin')
    @patch('netdoc_collector.core.scanner.SSHDetect')
    @patch.object(NetworkScanner, '_check_port', return_value=True)
    def test_collector_with_network_scan(
        self, _mock_check_port, mock_ssh_detect, mock_get_plugin, tmp_path, monkeypatch
    ):
        """The static inventory and the network ranges of the job are both collected."""
        self.COLLECTOR.scan_networks = True
        self.COLLECTOR.network_ranges = ['10.0.0.1/32']
        self.COLLECTOR.save()
        mock_ssh_detect.return_value.autodetect.return_value = 'cisco_ios'
        mock_get_plugin.side_effect = lambda **kwargs: FakeVendorPlugin(**kwargs)

        assert self._run_collector(monkeypatch, tmp_path) == 0

        assert RawOutput.objects.count() == 2
        job = DiscoveryJob.objects.unfiltered().get(pk=self.JOB.pk)
        assert job.status == DiscoveryJob.JobStatusEnum.COMPLETED

    def test_job_is_failed_when_a_network_range_cannot_be_scanned(self, tmp_path, monkeypatch):
        """The backend accepts IPv6 ranges, the scanner does not."""
        self.COLLECTOR.scan_networks = True
        self.COLLECTOR.network_ranges = ['2001:db8::/64']
        self.COLLECTOR.save()

        assert self._run_collector(monkeypatch, tmp_path) == 5

        job = DiscoveryJob.objects.unfiltered().get(pk=self.JOB.pk)
        assert job.status == DiscoveryJob.JobStatusEnum.FAILED

    @patch('netdoc_collector.core.tasks.get_plugin')
    def test_job_is_failed_on_unexpected_error(self, mock_get_plugin, tmp_path, monkeypatch):
        """The backend allows one open job: a crash must not leave it claimed."""
        mock_get_plugin.side_effect = lambda **kwargs: FakeVendorPlugin(**kwargs)

        with (
            patch(
                'netdoc_collector.main.cleanup_old_snapshots', side_effect=PermissionError('nope')
            ),
            pytest.raises(PermissionError),
        ):
            self._run_collector(monkeypatch, tmp_path)

        job = DiscoveryJob.objects.unfiltered().get(pk=self.JOB.pk)
        assert job.status == DiscoveryJob.JobStatusEnum.FAILED

    @patch('netdoc_collector.core.tasks.get_plugin')
    def test_empty_log_message_is_not_pushed(self, mock_get_plugin, tmp_path, monkeypatch):
        """The backend rejects a whole request because of one empty log message."""

        class SilentLogPlugin(FakeVendorPlugin):
            def collect(self, task) -> dict:
                logging.warning('')
                return super().collect(task)

        mock_get_plugin.side_effect = lambda **kwargs: SilentLogPlugin(**kwargs)

        assert self._run_collector(monkeypatch, tmp_path) == 0

        assert RawOutput.objects.count() == 1

    @patch('netdoc_collector.core.tasks.get_plugin')
    def test_job_is_failed_when_a_push_fails(self, mock_get_plugin, tmp_path, monkeypatch, caplog):
        mock_get_plugin.side_effect = lambda **kwargs: FakeVendorPlugin(**kwargs)

        with patch.object(
            NetDocSyncClient,
            'discovery_jobs_push_discovered_device',
            side_effect=NetDocError('rejected', 400),
        ):
            assert self._run_collector(monkeypatch, tmp_path) == 9

        assert 'Push failed for host' in caplog.text
        job = DiscoveryJob.objects.unfiltered().get(pk=self.JOB.pk)
        assert job.status == DiscoveryJob.JobStatusEnum.FAILED

    @patch('netdoc_collector.core.tasks.get_plugin')
    def test_job_is_failed_when_a_heartbeat_fails(
        self, mock_get_plugin, tmp_path, monkeypatch, caplog
    ):
        collecting = Event()

        class WaitingPlugin(FakeVendorPlugin):
            def collect(self, task) -> dict:
                collecting.set()
                assert self.cancel_event.wait(10)
                return super().collect(task)

        def heartbeat(*_args, **_kwargs):
            # The first call validates the token, the second one fails during the collection.
            if mock_heartbeat.call_count > 1:
                collecting.wait(10)
                raise NetDocError('unreachable')

        mock_get_plugin.side_effect = lambda **kwargs: WaitingPlugin(**kwargs)

        with patch.object(
            NetDocSyncClient, 'collectors_heartbeat', side_effect=heartbeat
        ) as mock_heartbeat:
            assert self._run_collector(monkeypatch, tmp_path) == 9

        assert 'Collector heartbeat failed' in caplog.text
        job = DiscoveryJob.objects.unfiltered().get(pk=self.JOB.pk)
        assert job.status == DiscoveryJob.JobStatusEnum.FAILED

    def test_unreachable_backend(self, tmp_path, monkeypatch):
        self.URL = 'http://127.0.0.1:1'

        assert self._run_collector(monkeypatch, tmp_path) == 11
