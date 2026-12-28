"""Configuration files are loaded, and the examples of the repository are valid."""

import json
from pathlib import Path

import pytest
from nornir.core.plugins.inventory import InventoryPluginRegister

from netdoc_collector.core.ansible_inventory import NetDocAnsibleInventory
from netdoc_collector.core.utils import load_config
from netdoc_collector.plugins.dispatcher import PLUGIN_REGISTRY

ROOT = Path(__file__).parents[2]


@pytest.mark.parametrize('content', [None, ''], ids=['missing', 'empty'])
def test_no_configuration(tmp_path, content):
    """A missing or empty file is an empty configuration."""
    path = tmp_path / 'config.yaml'
    if content is not None:
        path.write_text(content)

    assert load_config(str(path)) == {}


def test_yaml_error_does_not_quote_the_file(tmp_path):
    """A YAML error must not reveal a password."""
    secrets = tmp_path / 'secrets.yaml'
    secrets.write_text('password: "s3cret\n')

    with pytest.raises(ValueError, match='Invalid YAML') as error:
        load_config(str(secrets))

    assert 's3cret' not in str(error.value)
    assert error.value.__suppress_context__


def test_example_configuration_files():
    """The example YAML files can be loaded."""
    assert load_config(str(ROOT / 'config-example.yaml'))['backend']
    credentials = load_config(str(ROOT / 'secrets-example.yaml'))['credentials']
    assert all(credential['username'] and credential['password'] for credential in credentials)


def test_example_inventory():
    """The example inventory uses known plugins."""
    InventoryPluginRegister.register('NetDocAnsibleInventory', NetDocAnsibleInventory)
    inventory = json.loads((ROOT / 'inventory-example.json').read_text())

    hosts = NetDocAnsibleInventory(inventory).load().hosts

    assert hosts and all(host['netdoc_plugin'] in PLUGIN_REGISTRY for host in hosts.values())
