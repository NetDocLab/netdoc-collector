"""Ansible inventory support for Nornir.

This module exposes an Ansible-style inventory dictionary to Nornir as an
inventory object.
"""

import logging

from nornir.core.inventory import (
    ConnectionOptions,
    Defaults,
    Group,
    Groups,
    Host,
    Hosts,
    Inventory,
    ParentGroups,
)


class NetDocAnsibleInventoryError(Exception):
    pass


class NetDocAnsibleInventory:
    def __init__(self, inventory: dict) -> None:
        """Initialize the inventory plugin.

        Args:
            inventory: Ansible-style inventory dictionary.
        """
        if not isinstance(inventory, dict):
            raise NetDocAnsibleInventoryError('Inventory is not valid')
        logging.info('Reading inventory from dict')
        self.inventory = inventory

        # Inventory format validation occurs during Nornir host construction.

    def load(self) -> Inventory:
        """Load the current inventory into a Nornir inventory object."""
        defaults = Defaults()
        hosts = Hosts()
        groups = Groups()

        # Add "all" group
        groups['all'] = Group('all')

        # Load groups from top-level keys, excluding reserved Ansible keys
        _RESERVED_KEYS = {'_meta', 'all'}
        for group_name in self.inventory:
            if group_name not in _RESERVED_KEYS:
                groups[group_name] = Group(group_name)

        # Load hosts
        for inventory_hostname, host_data in self.inventory['_meta']['hostvars'].items():
            connection_options: dict[str, ConnectionOptions] = {}

            # The backend calls AOS-CX "aruba_oscx", Netmiko calls it "aruba_aoscx".
            if host_data.get('netmiko_device_type') == 'aruba_oscx':
                host_data = host_data | {'netmiko_device_type': 'aruba_aoscx'}

            # Collect groups this host belongs to
            host_groups = ParentGroups()
            for group_name, group_data in self.inventory.items():
                if group_name not in _RESERVED_KEYS and inventory_hostname in group_data.get(
                    'hosts', []
                ):
                    host_groups.append(groups[group_name])

            netmiko_extras: dict[str, int | str] = {
                'conn_timeout': 60,
                'banner_timeout': 60,
                'auth_timeout': 60,
            }
            ansible_become = host_data.get('ansible_become', '')
            ansible_become_password = host_data.get('ansible_become_password', '')
            if ansible_become == 'yes' and ansible_become_password:
                netmiko_extras['secret'] = ansible_become_password
            connection_options['netmiko'] = ConnectionOptions(extras=netmiko_extras)

            hosts[inventory_hostname] = Host(
                name=inventory_hostname,
                hostname=host_data.get('ansible_host'),
                username=host_data.get('ansible_user'),
                password=host_data.get('ansible_password'),
                port=host_data.get('ansible_port'),
                platform=host_data.get('netmiko_device_type'),
                data=host_data,
                groups=host_groups,
                connection_options=connection_options,
            )

        return Inventory(hosts=hosts, groups=groups, defaults=defaults)
