"""Fixtures shared by unit and integration tests. Keep it free of backend imports."""

import logging
import signal
from unittest.mock import patch

import pytest

from netdoc_collector.core.utils import MainLogCollector
from netdoc_collector.main import main


@pytest.fixture
def run_collector(tmp_path, monkeypatch, caplog):
    """Run the command line in an empty working directory and return the exit code."""
    # pytest owns the root handlers, so main() cannot set the level itself.
    caplog.set_level(logging.INFO)
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv('NETDOC_TOKEN', raising=False)
    signals = [signal.SIGINT, signal.SIGTERM, signal.SIGHUP]
    previous = {signum: signal.getsignal(signum) for signum in signals}

    def run(*args: str) -> int:
        """Call main() with the given command line arguments."""
        with patch('sys.argv', ['netdoc-collector', *args]):
            return main()

    yield run

    # main() installs signal handlers and, on some early exits, leaves its log handler.
    for signum, handler in previous.items():
        signal.signal(signum, handler)
    root = logging.getLogger()
    for log_handler in [h for h in root.handlers if isinstance(h, MainLogCollector)]:
        root.removeHandler(log_handler)
