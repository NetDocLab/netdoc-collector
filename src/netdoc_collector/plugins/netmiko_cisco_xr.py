"""Netmiko plugin for Cisco XR devices."""

from nornir.core.task import Task

from .base import BasePlugin


class NetmikoCiscoXrPlugin(BasePlugin):
    """Netmiko plugin for Cisco XR devices."""

    @staticmethod
    def commands(vrf=None) -> list[str]:
        if vrf:
            # VRF aware commands
            if vrf == 'default':
                # Default VRF is blank
                return [
                    'show arp',
                    'show route connected',
                    'show route static',
                    'show route rip',
                    'show route bgp',
                    'show route eigrp',
                    'show route ospf',
                    'show route isis',
                ]
            return [
                f'show arp vrf {vrf}',
                f'show route vrf {vrf}',
            ]

        # Standard commands
        return [
            'admin show inventory',
            'show bgp neighbors',
            'show bgp summary',
            'show cdp neighbors detail',
            'show eigrp neighbors',
            'show hsrp',
            'show interfaces',
            'show inventory',
            'show ipv4 vrf all interface',
            'show lldp neighbors',
            'show ospf neighbor',
            'show running-config | include hostname',
            'show running-config',
            'show vrf all detail',
            'show vrrp',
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
            vrfs = self.vrf_names(parsed_payload, 'show vrf all detail', key='vrf')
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
