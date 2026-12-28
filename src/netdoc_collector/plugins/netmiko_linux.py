"""Netmiko plugin for Linux devices."""

from nornir.core.task import Task

from .base import BasePlugin


class NetmikoLinuxAnyPlugin(BasePlugin):
    """Netmiko plugin for Linux devices."""

    @staticmethod
    def commands(vrf=None) -> list[str]:
        """Return the standard commands, or those of one VRF."""
        if vrf:
            if vrf == 'default':
                # The default VRF is queried without naming it.
                return [
                    'ip neigh show',
                    'ip route show',
                ]
            return [
                f'ip neigh show vrf {vrf}',
                f'ip route show vrf {vrf}',
            ]

        return [
            'hostname',
            'ip link show',
            'ip address show',
            'ip vrf show',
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

            vrfs = self.vrf_names(parsed_payload, 'ip vrf show')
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

        if not raw_payload:
            raise RuntimeError(f'No data collected for host {host.name}')
        return {'raw_outputs': raw_payload, 'parsed_outputs': parsed_payload}
