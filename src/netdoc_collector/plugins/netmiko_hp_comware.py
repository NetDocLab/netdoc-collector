"""Netmiko plugin for HP Comware devices."""

from nornir.core.task import Task

from .base import BasePlugin


class NetmikoHpComwarePlugin(BasePlugin):
    """Netmiko plugin for HP Comware devices."""

    @staticmethod
    def commands() -> list[str]:
        # Standard commands
        return [
            'display current-configuration',
            # Depending on version, "brief" may be unsupportted
            'display vlan brief',
            'display vlan all',
            # Depending on version, "verbose" may be unsupportted
            'display lldp neighbor-information verbose',
            'display lldp neighbor-information list',
            'display ip vpn-instance',
            'display interface',
            'display ip interface',
            'display mac-address',
            'display link-aggregation verbose',
            'display device manuinfo',
            # Unsupported
            'display version',
            'display logbuffer level 6',
            'display stp',
            'display port trunk',
            'display vrrp',
            'display ospf peer',
            'display bgp peer',
        ]

    def collect(self, task: Task) -> dict[str, dict]:
        host = task.host
        netmiko_device_type = host.data.get('netmiko_device_type')
        raw_payload: dict[str, str] = {}
        parsed_payload: dict[str, list] = {}

        try:
            # Running Standard commands
            for cmd in self.commands():
                raw_output, parsed_output = self.run_netmiko_cmd(task, netmiko_device_type, cmd)
                if raw_output is not None:
                    raw_payload[cmd] = raw_output
                if parsed_output:
                    parsed_payload[cmd] = parsed_output

        except Exception as exc:
            # Only the type: the message of a parser error may quote the configuration.
            self.stop_collection(exc)

        # Return raw_payload
        if not raw_payload:
            raise RuntimeError(f'No data collected for host {host.name}')
        return {'raw_outputs': raw_payload, 'parsed_outputs': parsed_payload}
