"""Per-host discovery task, and the calls that report to the backend.

In managed mode each host is pushed, with its own log records, as soon as it is collected.
"""

import json
import logging
from pathlib import Path
from threading import Event

from netdoc_sdk import AuthenticationError, NetDocError, PermissionDeniedError
from netdoc_sdk.client import NetDocSyncClient
from nornir.core.task import Result, Task

from netdoc_collector.core.utils import (
    collect_task_logs,
    format_log_record,
    report_with_job,
    safe_filename,
)
from netdoc_collector.plugins.dispatcher import PLUGIN_REGISTRY, get_plugin

# Without these a device cannot be reached or collected.
_REQUIRED_HOSTVARS = (
    'ansible_host',
    'ansible_user',
    'ansible_password',
    'netdoc_plugin',
    'netmiko_device_type',
)


def send_collector_heartbeat(
    collector_client: NetDocSyncClient,
    name: str,
    version: str,
    stop_event: Event,
    cancel_event: Event,
) -> None:
    """Send a heartbeat every 30 seconds until stop_event is set.

    A failed heartbeat aborts the run, so that the job is closed as failed.
    """
    while not stop_event.is_set():
        try:
            collector_client.collectors_heartbeat(name=name, version=version)
        except Exception:
            logging.exception('Collector heartbeat failed')
            _abort_run(cancel_event, stop_event)
            return
        stop_event.wait(30)


def mark_job_as_completed(
    collector_client: NetDocSyncClient,
    id: str,
    claim_token: str,
    status: str,
    logs: list[logging.LogRecord],
) -> None:
    """Close the current discovery job with the requested final status.

    Used for both the normal end-of-run flow and signal-driven shutdown.

    Args:
        collector_client: NetDoc SDK client instance.
        id: discovery job identifier.
        claim_token: claim token for the current collector.
        status: final status ('completed', 'failed', or 'cancelled').
        logs: job-level log records to attach to the completion request.

    Raises:
        NetDocError: propagated so callers can react with a distinct exit
            code when needed.
    """
    if status == 'completed':
        logging.info('Closing discovery job %s as %s', id, status)
    else:
        logging.warning('Closing discovery job %s as %s', id, status)

    collector_client.discovery_jobs_complete(
        id=id,
        claim_token=claim_token,
        data={
            'status': status,
            'logs': [format_log_record(r) for r in (logs or [])],
        },
    )


def _inventory_problems(data: dict) -> list[str]:
    """List what prevents the collection of a host, without quoting any secret.

    Args:
        data: inventory variables of the host.

    Returns:
        list[str]: one message per problem, empty when the host can be collected.
    """
    problems = []
    if missing := [name for name in _REQUIRED_HOSTVARS if not data.get(name)]:
        problems.append(
            f'missing {", ".join(missing)} (only _meta.hostvars is read, not group variables)'
        )

    plugin = data.get('netdoc_plugin')
    device_type = data.get('netmiko_device_type')
    if plugin and plugin not in PLUGIN_REGISTRY:
        problems.append(f"unknown netdoc_plugin '{plugin}'")
    # The device type, not the plugin, selects between SSH and Telnet.
    elif (
        plugin
        and device_type
        and plugin.endswith(':telnet') != str(device_type).endswith('_telnet')
    ):
        problems.append(
            f"netmiko_device_type '{device_type}' does not match the transport of '{plugin}'"
        )
    return problems


def discovery_task(
    task: Task,
    report_path: Path,
    client: NetDocSyncClient | None,
    job_id: str | None,
    claim_token: str | None,
    idempotency_key: str | None,
    cancel_event: Event,
    stop_event: Event,
    cmd_timeout: int,
) -> Result:
    """Collect one host, save the result and, in managed mode, push it.

    A host that has not started when the job is cancelled is skipped.

    Args:
        task: Nornir task instance.
        report_path: directory used to store raw reports.
        client: NetDoc SDK client; None in stand-alone mode.
        job_id: discovery job identifier (managed mode only).
        claim_token: claim token for the current collector (managed mode only).
        idempotency_key: job idempotency key (managed mode only).
        cancel_event: shared event set when the backend reports the job as
            cancelling.
        stop_event: shared event set when the job must be closed as failed.
        cmd_timeout: per-command timeout in seconds.

    Returns:
        Nornir Result object.
    """
    host = task.host
    netdoc_plugin = host.data.get('netdoc_plugin')

    if cancel_event.is_set():
        logging.warning("Skipping host '%s': job is canceling", host.name)
        return Result(
            host=host,
            failed=True,
            exception=RuntimeError('Job canceled before this host started'),
            result=None,
        )

    with collect_task_logs() as task_logs:
        if problems := _inventory_problems(host.data):
            exc = ValueError(
                f"Host '{host.name}' skipped, invalid inventory: {'; '.join(problems)}"
            )
            logging.error(str(exc))
            result = Result(host=host, failed=True, exception=exc, result=None)
        else:
            try:
                plugin = get_plugin(
                    host_data=dict(host.data),
                    host_name=host.name,
                    plugin=str(netdoc_plugin),
                    report_path=report_path,
                    cmd_timeout=cmd_timeout,
                )
                plugin.cancel_event = cancel_event
                netdoc_output = plugin.collect(task)
                result = Result(
                    host=host,
                    result=netdoc_output,
                    failed=plugin.failed or task.results.failed or cancel_event.is_set(),
                )
            except Exception as exc:
                logging.exception('Discovery failed on host %s', host.name)
                result = Result(host=host, failed=True, exception=exc, result=None)
            finally:
                # Release the device session as soon as the host is done.
                task.host.close_connections()

        _write_local_data(
            host=host,
            result=result,
            task_logs=task_logs,
            report_path=report_path,
        )

        # Pushing from the worker thread bounds concurrent pushes to num_workers.
        if (
            client is not None
            and job_id is not None
            and claim_token is not None
            and idempotency_key is not None
        ):
            collected = len(task_logs)
            pushed = _push_discovered_device(
                client=client,
                job_id=job_id,
                claim_token=claim_token,
                idempotency_key=idempotency_key,
                host=host,
                result=result,
                task_logs=task_logs,
                cancel_event=cancel_event,
                stop_event=stop_event,
            )
            device_id = host.data.get('netdoc_id')
            if pushed:
                # The logs sent with the host end where the push starts.
                report_with_job(task_logs[collected:], device_id)
            else:
                result.failed = True
                report_with_job(task_logs, device_id)

    return result


def _write_local_data(
    host,
    result: Result,
    task_logs: list[logging.LogRecord],
    report_path: Path,
) -> None:
    """Write the metadata file of a host.

    Args:
        host: Nornir host object.
        result: result already computed for the host's discovery task.
        task_logs: log records captured while processing this host.
        report_path: per-run report directory (output_dir/<timestamp>).
    """
    payload = {
        'name': host.name,
        'username': host.data.get('ansible_user'),
        'discovery_address': host.data.get('ansible_host'),
        'discovery_mode': host.data.get('netdoc_plugin'),
        'canonical_device': host.data.get('netdoc_id'),
        'credential': host.data.get('netdoc_credential_id'),
        'raw_payload': None if result.failed else result.result,
        'logs': [format_log_record(r) for r in task_logs],
    }

    # No plugin may have created the directory, e.g. when the plugin is unknown.
    report_path.mkdir(parents=True, exist_ok=True)

    log_file = safe_filename(host.name)
    with open(report_path / f'{log_file}-meta.json', 'w', encoding='utf-8') as fh:
        json.dump(payload, fh, indent=2)


def _push_discovered_device(
    client: NetDocSyncClient,
    job_id: str,
    claim_token: str,
    idempotency_key: str,
    host,
    result: Result,
    task_logs: list[logging.LogRecord],
    cancel_event: Event,
    stop_event: Event,
) -> bool:
    """Push raw and parsed outputs plus task logs for a single host.

    A failed push is logged and the other hosts go on. A token which is refused
    aborts the whole run instead: both events are set so that no other host is
    collected or pushed and the job is closed as failed.
    It does not raise, to keep the result already computed for the host.

    If the backend reports the job status as cancelling, the shared event is
    set so that other in-flight or pending tasks stop promptly.

    Args:
        client: NetDoc SDK client.
        job_id: discovery job identifier.
        claim_token: claim token for the current collector.
        idempotency_key: job idempotency key.
        host: Nornir host object.
        result: result already computed for the host's discovery task.
        task_logs: log records captured while processing this host.
        cancel_event: shared event set when the backend reports that the job is
            being cancelled.
        stop_event: shared event set when the job must be closed as failed.

    Returns:
        bool: True when the backend has received the host.
    """
    if stop_event.is_set():
        logging.warning("Not pushing host '%s': the run has been aborted", host.name)
        return False

    try:
        payload = {
            'raw_payload': result.result,
            'logs': [format_log_record(r) for r in task_logs],
            'idempotency_key': idempotency_key,
        }
        if host.data.get('netdoc_id'):
            # A device already known to the backend
            payload['canonical_device'] = host.data.get('netdoc_id')
        else:
            # A new device, found by a scan
            payload['discovery_mode'] = host.data.get('netdoc_plugin')
            payload['discovery_address'] = host.data.get('ansible_host')
            payload['credential'] = host.data.get('netdoc_credential_id')
        response = client.discovery_jobs_push_discovered_device(
            id=job_id,
            claim_token=claim_token,
            data=payload,
        )
        logging.info("Push completed for host '%s'", host.name)

        # The SDK returns the status as an enum.
        if response.status.value == 'cancelling' and not cancel_event.is_set():
            logging.warning('Backend reported job as cancelling — stopping further hosts')
            cancel_event.set()
        return True
    except (AuthenticationError, PermissionDeniedError) as e:
        # No other host can be pushed with this token.
        logging.error("Push failed for host '%s': status=%s %s", host.name, e.status_code, e)
        _abort_run(cancel_event, stop_event)
    except NetDocError as e:
        logging.error(
            "Push failed for host '%s': status=%s %s",
            host.name,
            e.status_code,
            e,
        )
    except Exception as e:
        # Only the type: the message may quote the payload, which holds configurations.
        logging.error("Push failed for host '%s': %s", host.name, type(e).__name__)
    return False


def _abort_run(cancel_event: Event, stop_event: Event) -> None:
    """Stop the collection on all hosts, so that the job is closed as failed."""
    logging.error('Aborting the run: the job will be closed as failed')
    stop_event.set()
    cancel_event.set()
