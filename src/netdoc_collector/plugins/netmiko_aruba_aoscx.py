"""Netmiko plugin for Aruba AOS-CX devices."""

from nornir.core.task import Task

from .base import BasePlugin


class NetmikoArubaAoscxPlugin(BasePlugin):
    """Netmiko plugin for Aruba AOSCX devices."""

    @staticmethod
    def commands() -> list[str]:
        """Return the commands to run."""
        return [
            'show system',
            'show running-config',
            'show vlan',
            'show interface',
            'show lldp neighbor-info detail',
            'show mac-address-table',
            'show arp all-vrfs',
            'show ip interface brief',
            'show ip route all-vrfs',
            # Mostly without an NTC template: only the raw output is kept.
            'show vrf',
            'show cdp neighbor-info',
            'show lag',
            'show version',
            'show logging',
            'show spanning-tree',
        ]

    def collect(self, task: Task) -> dict[str, dict]:
        """Run the commands and return raw and parsed outputs."""
        host = task.host
        netmiko_device_type = host.data.get('netmiko_device_type')
        raw_payload: dict[str, str] = {}
        parsed_payload: dict[str, list] = {}

        try:
            for cmd in self.commands():
                raw_output, parsed_output = self.run_netmiko_cmd(task, netmiko_device_type, cmd)
                if raw_output is not None:
                    raw_payload[cmd] = raw_output
                if parsed_output:
                    parsed_payload[cmd] = parsed_output

        except Exception as exc:
            # Only the type: the message of a parser error may quote the configuration.
            self.stop_collection(exc)

        if not raw_payload:
            raise RuntimeError(f'No data collected for host {host.name}')
        return {'raw_outputs': raw_payload, 'parsed_outputs': parsed_payload}
