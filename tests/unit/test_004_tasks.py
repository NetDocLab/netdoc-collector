"""Unit tests for the files written for each host."""

from pathlib import Path

import pytest

from netdoc_collector.core.utils import safe_filename


@pytest.mark.parametrize('name', ['../../etc/passwd', '/etc/passwd', 'a\\b', '..', '.', ''])
def test_safe_filename_stays_inside_the_directory(tmp_path: Path, name):
    assert (tmp_path / safe_filename(name)).resolve().parent == tmp_path.resolve()


def test_safe_filename_keeps_regular_names():
    assert safe_filename('sw1.example.com') == 'sw1.example.com'
