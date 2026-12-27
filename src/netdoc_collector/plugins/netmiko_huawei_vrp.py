"""Netmiko plugin for Huawei VRP devices."""

from nornir.core.task import Task

from .base import BasePlugin


class NetmikoHuaweiVrpPlugin(BasePlugin):
    """Netmiko plugin for Huawei VRP devices."""

    @staticmethod
    def commands(vrf=None) -> list[str]:
        if vrf:
            # VRF aware commands
            if vrf == 'default':
                # Default VRF is blank
                return [
                    'display ip routing-table verbose',
                ]
            return [
                f'display ip routing-table vpn-instance {vrf} verbose',
            ]

        # Standard commands
        return [
            'display current-configuration | include sysname',
            'display current-configuration',
            'display device manufacture-info',
            'display lldp neighbor',
            'display ip vpn-instance',
            'display interface',
            'display ip vpn-instance interface',
            'display eth-trunk',
            'display ip interface',
            'display vlan all',
            'display lldp neighbor brief',
            'display arp all',
            'display mac-address',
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

            # Running VRF aware commands
            vrfs = self.vrf_names(parsed_payload, 'display ip vpn-instance')
            for vrf in vrfs:
                for cmd in self.commands(vrf=vrf):
                    raw_text, parsed_text = self.run_netmiko_cmd(task, netmiko_device_type, cmd)
                    if raw_text is not None:
                        raw_payload[cmd] = raw_text
                    if parsed_text:
                        parsed_payload[cmd] = parsed_text

        except Exception as exc:
            # Only the type: the message of a parser error may quote the configuration.
            self.stop_collection(exc)

        # Return raw_payload
        if not raw_payload:
            raise RuntimeError(f'No data collected for host {host.name}')
        return {'raw_outputs': raw_payload, 'parsed_outputs': parsed_payload}
