"""Unit tests: credentials must not leak into logs or readable files."""

from unittest.mock import patch

from netdoc_collector.main import main


def test_invalid_inventory_is_not_logged(tmp_path, monkeypatch, caplog):
    (tmp_path / 'inventory.json').write_text('[{"ansible_password": "s3cret"}]')
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv('NETDOC_TOKEN', raising=False)

    with patch('sys.argv', ['collector']):
        assert main() == 12

    assert 's3cret' not in caplog.text
