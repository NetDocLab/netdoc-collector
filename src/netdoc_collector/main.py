#!/usr/bin/env python3
"""Command-line entry point of NetDoc Collector.

In stand-alone mode a run either scans networks (with --network), merging the devices found into
the inventory file, or collects the devices of the inventory.

In managed mode inventory and networks come from a backend job. The inventory is collected while
the networks are scanned in the background, and the job is closed when both have finished.
"""

import argparse
import getpass
import ipaddress
import json
import logging
import os
import signal
import socket
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from importlib.metadata import version
from pathlib import Path
from threading import Event, Thread

from netdoc_sdk.client import NetDocSyncClient
from netdoc_sdk.exceptions import NetDocError
from nornir import InitNornir
from nornir.core.plugins.inventory import InventoryPluginRegister

from netdoc_collector.core.ansible_inventory import (
    NetDocAnsibleInventory,
    NetDocAnsibleInventoryError,
)
from netdoc_collector.core.scanner import NetworkScanner
from netdoc_collector.core.tasks import (
    discovery_task,
    mark_job_as_completed,
    send_collector_heartbeat,
)
from netdoc_collector.core.utils import (
    REPORT_PATH_FMT,
    MainLogCollector,
    cleanup_old_snapshots,
    load_config,
)

logger = logging.getLogger(__name__)

LOG_FILE = 'netdoc_collector.log'


def _stop_background_threads(threads: list[Thread], stop_event: Event) -> None:
    """Signal all background threads to stop and wait for them to finish.

    Args:
        threads: running background threads that should be stopped.
        stop_event: shared event used to request shutdown.
    """
    stop_event.set()
    for thread in threads:
        thread.join(timeout=5)
    threads.clear()


def main() -> int:
    """Run the collector and fail the claimed job if the run crashes.

    The backend allows only one open discovery job and has no job timeout, so a
    job must never be left claimed.

    Returns:
        int: exit code, see _run().
    """
    on_crash: list[Callable[[], None]] = []
    try:
        return _run(on_crash)
    except Exception:
        logger.exception('Collector failed')
        for close_job in on_crash:
            close_job()
        raise


def _run(on_crash: list[Callable[[], None]]) -> int:
    """Parse CLI arguments and run the collector workflow.

    Args:
        on_crash: filled with the callback that fails the job, once it is claimed.

    Returns:
        int: exit code. Zero indicates success; non-zero values indicate
            failures or abnormal termination.
    """

    parser = argparse.ArgumentParser(description='NetDoc collector')

    # Stand-alone + managed mode
    parser.add_argument('-c', '--config', default='config.yaml', help='Path to config.yaml')
    parser.add_argument('-d', '--debug', action='store_true', help='Enable debug logging')
    parser.add_argument('-o', '--output', help='Override output directory')
    parser.add_argument('-r', '--retention', help='Override retention', type=int)
    parser.add_argument('-t', '--cmd-timeout', help='Override CMD timeout', type=int)
    parser.add_argument('-w', '--workers', help='Override worker instances', type=int)

    # Stand-alone mode
    parser.add_argument(
        '-n',
        '--network',
        action='append',
        help='Networks to scan (CIDR, can be specified multiple times)',
    )
    parser.add_argument('-i', '--inventory', help='Override local inventory file')
    parser.add_argument('-s', '--secrets', default='secrets.yaml', help='Path to secrets.yaml')

    # Managed mode
    parser.add_argument('-T', '--timeout', help='Override backend timeout', type=int)
    parser.add_argument('-u', '--url', help='Override backend URL')
    parser.add_argument('--token', default=None, help='Override API token')
    parser.add_argument('--insecure', action='store_true', help='Override backend insecure cert')

    args = parser.parse_args()

    # Logs, reports and inventory hold credentials or device secrets: owner only.
    os.umask(0o077)
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s  %(levelname)-8s  %(name)s  %(message)s',
        datefmt='%Y-%m-%dT%H:%M:%S',
        handlers=[
            logging.FileHandler(LOG_FILE),
            logging.StreamHandler(sys.stdout),
        ],
    )
    # The umask does not change files left by previous runs.
    os.chmod(LOG_FILE, 0o600)

    # The HTTP client logs every request at INFO level: show them only when debugging.
    logging.getLogger('httpx2').setLevel(logging.NOTSET if args.debug else logging.WARNING)

    # Nornir logs the arguments of a task, claim token included. Paramiko logs from its own
    # threads, which belong to no host: plugins log each connection instead.
    logging.getLogger('nornir.core').setLevel(logging.WARNING)
    logging.getLogger('paramiko').setLevel(logging.NOTSET if args.debug else logging.WARNING)

    # Settings of both modes
    cfg = load_config(args.config)
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
        # Netmiko logs everything it reads at debug level, configurations included.
        logging.getLogger('netmiko').setLevel(logging.INFO)

    cmd_timeout = args.cmd_timeout or cfg.get('cmd_timeout') or 300
    num_workers = args.workers or cfg.get('workers') or 10
    output_dir = args.output or cfg.get('output', './output')
    retention = args.retention or cfg.get('retention') or 5
    report_path = Path(output_dir) / Path(datetime.now().strftime(REPORT_PATH_FMT))

    MODULE_PATH = os.path.dirname(os.path.abspath(__file__))
    NTC_TEMPLATES_DIR = os.path.join(MODULE_PATH, 'ntc_templates')
    if os.path.isdir(NTC_TEMPLATES_DIR):
        logger.debug(f'Using local NTC Templates from {NTC_TEMPLATES_DIR}')
        os.environ.setdefault('NET_TEXTFSM', NTC_TEMPLATES_DIR)
    else:
        logger.warning(f'Local NTC Templates not found in {NTC_TEMPLATES_DIR}')

    # Stand-alone mode settings
    inventory_file = args.inventory or cfg.get('inventory', 'inventory.json')
    input_networks = args.network or []

    # Managed mode settings
    backend_data = cfg.get('backend') or {}  # an empty section is None
    backend_timeout = args.timeout or backend_data.get('timeout') or 300
    backend_token = os.getenv('NETDOC_TOKEN') or args.token or backend_data.get('token')
    backend_url = args.url or backend_data.get('url', 'http://localhost:8000')
    backend_insecure = args.insecure or backend_data.get('insecure', False)

    background_threads: list[Thread] = []
    cancel_event = Event()
    claim_token: str | None = None
    client: NetDocSyncClient | None = None
    collector_name = f'{getpass.getuser()}@{socket.getfqdn()}'
    collector_version = version('netdoc-collector')
    idempotency_key: str | None = None
    job_id: str | None = None
    job_log_collector: MainLogCollector | None = None
    # Set by any background task to abort the run.
    stop_event = Event()

    # Register once, before the main thread and the scan thread create Nornir instances.
    InventoryPluginRegister.register('NetDocAnsibleInventory', NetDocAnsibleInventory)

    # State of the background scan, used in managed mode only.
    scan_executor: ThreadPoolExecutor | None = None
    scan_future = None
    scanner: NetworkScanner | None = None
    scan_completed_hosts = 0
    scan_failed_hosts = 0
    scan_crashed = False

    def _handle_signal(signum, frame) -> None:
        """Close the job, stop the background work and exit."""
        logger.warning('Signal %d received', signum)
        if job_id and claim_token:
            job_logs = job_log_collector.drain() if job_log_collector else []
            cancelled = cancel_event.is_set() and not stop_event.is_set()
            final_status = 'cancelled' if cancelled else 'failed'
            try:
                mark_job_as_completed(
                    client,
                    id=job_id,
                    claim_token=claim_token,
                    status=final_status,
                    logs=job_logs,
                )
            except NetDocError as exc:
                logger.error('Failed to close job %s as %s: %s', job_id, final_status, exc)
            except Exception:
                logging.exception('Unexpected error closing job %s on signal', job_id)
        # Nornir and the scanner wait for their threads on exit: stop queued hosts.
        cancel_event.set()
        if scan_executor is not None:
            scan_executor.shutdown(wait=False, cancel_futures=True)
        _stop_background_threads(background_threads, stop_event)
        sys.exit(1)

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)
    # A closed terminal or SSH session. Windows has no SIGHUP, and nohup ignores it.
    if hasattr(signal, 'SIGHUP') and signal.getsignal(signal.SIGHUP) != signal.SIG_IGN:
        signal.signal(signal.SIGHUP, _handle_signal)

    # A backend URL and a token select managed mode.
    if backend_url and backend_token:
        job_log_collector = MainLogCollector()
        logging.getLogger().addHandler(job_log_collector)

        logger.info(
            'Running in managed mode (backend_url=%s, collector_name=%s)',
            backend_url,
            collector_name,
        )
        client = NetDocSyncClient(
            base_url=backend_url,
            token=backend_token,
            timeout=backend_timeout,
            verify=not backend_insecure,
        )

        # Single heartbeat to validate token
        try:
            client.collectors_heartbeat(name=collector_name, version=collector_version)
        except NetDocError as exc:
            logger.error(exc)
            logging.getLogger().removeHandler(job_log_collector)
            return 11

        # Keep sending heartbeats in the background.
        heartbeat_thread = Thread(
            target=send_collector_heartbeat,
            kwargs={
                'collector_client': client,
                'name': collector_name,
                'version': collector_version,
                'stop_event': stop_event,
                'cancel_event': cancel_event,
            },
            daemon=True,
            name='heartbeat',
        )
        heartbeat_thread.start()
        background_threads.append(heartbeat_thread)

    elif input_networks:
        logger.info('Running in stand-alone mode (scan)')

        secrets = load_config(args.secrets)
        credentials = secrets.get('credentials', {})
        if not credentials:
            logger.error('No credentials found in %s', args.secrets)
            return 6

        networks = []
        for input_network in input_networks:
            try:
                network = ipaddress.IPv4Network(input_network, strict=False)
            except (ipaddress.NetmaskValueError, ValueError):
                logger.error('Network %s is invalid', input_network)
                return 5
            networks.append(network)

        scan_workers = num_workers * 2
        scanner = NetworkScanner(
            cancel_event=cancel_event,
            cmd_timeout=cmd_timeout,
            concurrency=scan_workers,
            credentials=credentials,
            networks=networks,
            ports=[22, 23, 80, 443],
            report_path=report_path,
            timeout=5,
        )
        logger.info('Starting scan with %d workers', scan_workers)
        hosts = scanner.scan()
        scan_completed_hosts, scan_failed_hosts = NetworkScanner.summarize_discovery(hosts)
        logger.info(
            'Scan-triggered discovery completed on %d/%d host(s)',
            scan_completed_hosts,
            scan_completed_hosts + scan_failed_hosts,
        )
        scanner.complete(hosts, inventory_file=inventory_file)
        return 0

    elif inventory_file:
        logger.info('Running in stand-alone mode (discovery)')
        try:
            logger.info('Loading inventory file: %s', inventory_file)
            with open(inventory_file) as fh:
                inventory = json.load(fh)
        except FileNotFoundError:
            logger.warning('Inventory file not found: %s', inventory_file)
            inventory = {'_meta': {'hostvars': {}}, 'all': {'hosts': []}}
        except json.JSONDecodeError:
            logger.error('Invalid JSON file: %s', inventory_file)
            return 3

    else:
        logger.error('At least inventory_file or backend_url + backend_token are required')
        return 4

    if client:

        def _fail_job() -> None:
            """Stop the scan and close the claimed job as failed."""
            cancel_event.set()
            if job_id and claim_token:
                try:
                    mark_job_as_completed(
                        client,
                        id=job_id,
                        claim_token=claim_token,
                        status='failed',
                        logs=job_log_collector.drain() if job_log_collector else [],
                    )
                except NetDocError as exc:
                    logger.error('Failed to close job %s: %s', job_id, exc)
            _stop_background_threads(background_threads, stop_event)

        try:
            job = client.discovery_jobs_claim()
            if not job:
                logger.info('No job to claim')
                _stop_background_threads(background_threads, stop_event)
                return 0
        except NetDocError as exc:
            logger.error(exc)
            _stop_background_threads(background_threads, stop_event)
            return 7

        job_id = job.id
        idempotency_key = job.idempotency_key
        claim_token = job.claim_token
        on_crash.append(_fail_job)
        inventory = job.inventory

        credentials = job.credentials
        input_networks = job.network_ranges
        excluded_addresses = job.known_ip_addresses

        networks = []
        for input_network in input_networks:
            try:
                network = ipaddress.IPv4Network(input_network, strict=False)
            except (ipaddress.NetmaskValueError, ValueError):
                logger.error('Network %s is invalid', input_network)
                _fail_job()
                return 5
            networks.append(network)

        # Not awaited here: the inventory is collected while the scan runs.
        scan_workers = num_workers * 2
        scanner = NetworkScanner(
            cancel_event=cancel_event,
            cmd_timeout=cmd_timeout,
            concurrency=scan_workers,
            credentials=credentials,
            networks=networks,
            ports=[22, 23, 80, 443],
            report_path=report_path,
            timeout=5,
            claim_token=claim_token,
            client=client,
            excluded_addresses=excluded_addresses,
            idempotency_key=idempotency_key,
            job_id=job_id,
            stop_event=stop_event,
        )
        logger.info('Starting scan with %d workers in the background', scan_workers)
        scan_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='scan')
        scan_future = scan_executor.submit(scanner.scan)

    # Abort early if a heartbeat already failed during setup.
    if stop_event.is_set():
        logger.error('A background thread failed during setup; aborting.')
        if client:
            _fail_job()
        return 9

    logger.info('Initialising Nornir (num_workers=%d)', num_workers)
    try:
        nr = InitNornir(
            runner={'plugin': 'threaded', 'options': {'num_workers': num_workers}},
            inventory={
                'plugin': 'NetDocAnsibleInventory',
                'options': {'inventory': inventory},
            },
            logging={'enabled': False},
        )
    except (NetDocAnsibleInventoryError, AttributeError, KeyError, TypeError):
        # The last three: JSON without the expected structure.
        # Never log the inventory itself: it holds passwords.
        logger.error('Invalid inventory')
        if client:
            _fail_job()
        return 12

    logger.info('Running collector on %d device(s)', len(nr.inventory.hosts))
    results = nr.run(
        task=discovery_task,
        report_path=report_path,
        cmd_timeout=cmd_timeout,
        client=client,
        job_id=job_id,
        idempotency_key=idempotency_key,
        claim_token=claim_token,
        cancel_event=cancel_event,
        stop_event=stop_event,
    )
    static_inventory_total = len(results.values())
    static_inventory_failed = sum(1 for r in results.values() if r.failed)
    static_inventory_completed = static_inventory_total - static_inventory_failed
    logger.info(
        'Static-inventory discovery completed on %i/%i hosts',
        static_inventory_completed,
        static_inventory_total,
    )

    # The job cannot be closed before the scan has finished.
    if scan_future is not None and scanner is not None:
        try:
            hosts = scan_future.result()
        except Exception:
            logger.exception('Scan phase failed')
            hosts = []
            scan_crashed = True
        finally:
            if scan_executor:
                scan_executor.shutdown(wait=True)

        scan_completed_hosts, scan_failed_hosts = NetworkScanner.summarize_discovery(hosts)
        logger.info(
            'Scan-triggered discovery completed on %d/%d host(s)',
            scan_completed_hosts,
            scan_completed_hosts + scan_failed_hosts,
        )

    # The job status depends on the hosts of both phases.
    total_hosts = static_inventory_total + scan_completed_hosts + scan_failed_hosts
    completed_hosts = static_inventory_completed + scan_completed_hosts
    failed_hosts = static_inventory_failed + scan_failed_hosts
    logger.info('Discovery completed on %i/%i hosts overall', completed_hosts, total_hosts)
    if failed_hosts:
        # Sent with the job: it says why the job did not go well. Details are on each host.
        logger.error(
            'Discovery failed on %i of %i host(s): see the device logs', failed_hosts, total_hosts
        )

    # Set by a failed heartbeat or push. Read it before stopping the threads, which sets it.
    aborted = stop_event.is_set()
    if aborted:
        logger.error('The run was aborted: a heartbeat failed or the token was refused')

    cleanup_old_snapshots(output_dir, retention)

    if client and job_id and claim_token:
        if aborted:
            final_status = 'failed'
        elif cancel_event.is_set():
            final_status = 'cancelled'
        elif scan_crashed or (total_hosts > 0 and completed_hosts == 0):
            # The scan crashed, or every host failed.
            final_status = 'failed'
        else:
            # Partial success, or nothing to discover.
            final_status = 'completed'

        job_logs = job_log_collector.drain() if job_log_collector else []
        try:
            mark_job_as_completed(
                client, id=job_id, claim_token=claim_token, status=final_status, logs=job_logs
            )
            logger.info('Job %s is %s', job_id, final_status)
        except NetDocError as exc:
            logger.error('Failed to complete job: %s', exc)
            if job_log_collector:
                logging.getLogger().removeHandler(job_log_collector)
            _stop_background_threads(background_threads, stop_event)
            return 10

    if job_log_collector:
        logging.getLogger().removeHandler(job_log_collector)

    _stop_background_threads(background_threads, stop_event)
    if aborted:
        return 9
    return 2 if failed_hosts or scan_crashed else 0


if __name__ == '__main__':
    sys.exit(main())
