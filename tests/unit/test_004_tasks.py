"""Unit tests for the files written for each host."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from nornir.core.task import Result

from netdoc_collector.core.tasks import _write_local_data
from netdoc_collector.core.utils import safe_filename


@pytest.mark.parametrize('name', ['../../etc/passwd', '/etc/passwd', 'a\\b', '..', '.', ''])
def test_safe_filename_stays_inside_the_directory(tmp_path: Path, name):
    assert (tmp_path / safe_filename(name)).resolve().parent == tmp_path.resolve()


def test_safe_filename_keeps_regular_names():
    assert safe_filename('sw1.example.com') == 'sw1.example.com'


def test_metadata_is_written_when_no_plugin_created_the_directory(tmp_path: Path):
    host = SimpleNamespace(name='sw1', data={})

    _write_local_data(host, Result(host=None, failed=True), [], tmp_path / 'snapshot')

    assert (tmp_path / 'snapshot' / 'sw1-meta.json').is_file()
