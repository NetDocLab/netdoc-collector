"""Shared helpers for configuration loading and report management.

This module provides utilities for snapshot cleanup, YAML configuration
loading, and structured log handling used across the collector.
"""

import logging
import re
import shutil
import threading
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import yaml

_task_local = threading.local()

REPORT_PATH_FMT = '%Y%m%d-%H%M%S'


class MainLogCollector(logging.Handler):
    """Collect log records that do not belong to a per-host task.

    Task-level records are isolated and pushed per host by collect_task_logs.
    This handler captures the remaining records emitted while a job is in
    progress, including heartbeat and setup messages.
    """

    def __init__(self):
        """Start with no records."""
        super().__init__(level=logging.INFO)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        """Keep the record, unless a host task already captures it."""
        if getattr(_task_local, 'active', False):
            # Already captured and pushed per-host by collect_task_logs.
            return
        self.records.append(record)

    def add(self, records: list[logging.LogRecord]) -> None:
        """Keep records of a host task which can no longer be pushed with the host."""
        self.records.extend(records)

    def drain(self) -> list[logging.LogRecord]:
        """Return and clear all records collected so far."""
        records = self.records
        self.records = []
        return records


class ThreadLogCollector(logging.Handler):
    """Collect log records emitted by the calling thread only.

    This is safe for Nornir's threaded runner because each worker thread
    processes one host synchronously from start to finish.
    """

    def __init__(self):
        """Bind the handler to the calling thread."""
        super().__init__(level=logging.INFO)
        self.thread_id = threading.get_ident()
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        """Keep the record if the bound thread emitted it."""
        if record.thread == self.thread_id:
            self.records.append(record)


@contextmanager
def collect_task_logs():
    """Temporarily capture log records emitted by the calling thread.

    The current thread is marked as active for the duration of the context so
    that main log collection does not capture the same records twice.
    """
    handler = ThreadLogCollector()
    root_logger = logging.getLogger()
    root_logger.addHandler(handler)
    _task_local.active = True
    try:
        yield handler.records
    finally:
        _task_local.active = False
        root_logger.removeHandler(handler)


def report_with_job(records: list[logging.LogRecord], device_id: str | None) -> None:
    """Send warnings and errors of a host with the job, marked with the device they are about."""
    problems = [record for record in records if record.levelno >= logging.WARNING]
    for record in problems:
        record.netdoc_device_id = device_id
    for handler in logging.getLogger().handlers:
        if isinstance(handler, MainLogCollector):
            handler.add(problems)


def format_log_record(record: logging.LogRecord) -> dict:
    """Convert a LogRecord into the payload shape expected by the backend."""
    entry = {
        'level': record.levelname,
        # The backend rejects the whole request if a message is blank.
        'message': record.getMessage().strip() or '(empty message)',
        'module': record.module,
        'func_name': record.funcName,
        'line_no': record.lineno,
        'process': record.process,
        'thread_name': record.threadName,
        'exception_type': type(record.exc_info[1]).__name__
        if record.exc_info and record.exc_info[1]
        else None,
    }
    if device_id := getattr(record, 'netdoc_device_id', None):
        entry['context'] = {'canonical_device_id': device_id}
    if record.exc_info:
        import traceback

        entry['traceback'] = ''.join(traceback.format_exception(*record.exc_info))
    return entry


def safe_filename(name: str) -> str:
    """Turn a host name (inventory or backend data) into a single path component."""
    name = re.sub(r'[/\\\x00]', '_', name)
    return '_' if name in ('', '.', '..') else name


def cleanup_old_snapshots(output_dir, retention):
    """Remove snapshot directories older than the configured retention limit.

    Args:
        output_dir (str | Path): base directory containing snapshot folders.
        retention (int): number of latest snapshots to keep.
    """
    try:
        if output_dir and retention:
            base = Path(output_dir)
            snapshot_dirs = sorted(
                [d for d in base.iterdir() if d.is_dir() and is_valid_report_dir(d.name)],
                reverse=True,
            )
            for d in snapshot_dirs[retention:]:
                logging.info('Deleted snapshot directory %s', d)
                shutil.rmtree(d)
    except FileNotFoundError:
        pass


def load_config(path: str) -> dict:
    """Load YAML configuration from a file path.

    Args:
        path (str): filesystem path to a YAML config file.

    Returns:
        dict: parsed configuration, or an empty dict when the file is missing.

    Raises:
        ValueError: the file is not valid YAML.
    """
    try:
        with open(path) as f:
            logging.info('Loading configuration from %s', path)
            return yaml.safe_load(f) or {}
    except FileNotFoundError:
        logging.warning('Cannot load configuration from %s', path)
    except yaml.YAMLError as exc:
        mark = getattr(exc, 'problem_mark', None)
        line = f' at line {mark.line + 1}' if mark else ''
        # "from None": the YAML error quotes the offending line, which may hold a password.
        raise ValueError(f'Invalid YAML in {path}{line}') from None
    return {}


def is_valid_report_dir(name):
    """Return True when a directory name matches the report timestamp format."""
    try:
        datetime.strptime(name, REPORT_PATH_FMT)
        return True
    except ValueError:
        return False
