"""Unit tests: credentials must not leak into logs or readable files."""

from unittest.mock import patch

import pytest

from netdoc_collector.core.utils import load_config
from netdoc_collector.main import main


def test_invalid_inventory_is_not_logged(tmp_path, monkeypatch, caplog):
    (tmp_path / 'inventory.json').write_text('[{"ansible_password": "s3cret"}]')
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
