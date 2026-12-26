"""Unit tests: credentials must not leak into logs or readable files."""

from unittest.mock import patch

import pytest

from netdoc_collector.core.scanner import NetworkScanner
from netdoc_collector.core.utils import load_config
from netdoc_collector.main import main


@pytest.mark.parametrize(
    'content',
    [
        '[{"ansible_password": "s3cret"}]',
        '{"ansible_password": "s3cret"}',
        '{"_meta": {"hostvars": {"sw1": "s3cret"}}}',
    ],
)
def test_invalid_inventory_is_not_logged(tmp_path, monkeypatch, caplog, content):
    (tmp_path / 'inventory.json').write_text(content)
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv('NETDOC_TOKEN', raising=False)

    with patch('sys.argv', ['collector']):
        assert main() == 12

    assert 's3cret' not in caplog.text


def test_yaml_error_does_not_quote_the_file(tmp_path):
    secrets = tmp_path / 'secrets.yaml'
    secrets.write_text('password: "s3cret\n')

    with pytest.raises(ValueError, match='Invalid YAML') as error:
        load_config(str(secrets))

    assert 's3cret' not in str(error.value)
    assert error.value.__suppress_context__


@pytest.mark.parametrize('existing', [False, True])
def test_inventory_is_readable_by_owner_only(tmp_path, existing):
    inventory = tmp_path / 'inventory.json'
    if existing:
        inventory.write_text('{}')
        inventory.chmod(0o644)

    NetworkScanner.complete([], inventory_file=str(inventory))

    assert inventory.stat().st_mode & 0o777 == 0o600


def test_invalid_inventory_is_kept_before_a_scan_replaces_it(tmp_path):
    inventory = tmp_path / 'inventory.json'
    inventory.write_text('{"hand-edited": ')

    NetworkScanner.complete([], inventory_file=str(inventory))

    backup = tmp_path / 'inventory.json.invalid'
    assert backup.read_text() == '{"hand-edited": '
    assert backup.stat().st_mode & 0o777 == 0o600
