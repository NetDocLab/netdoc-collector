"""Netmiko plugin for Cisco IOS devices."""

import logging

from nornir.core.task import Task

from .base import BasePlugin


class NetmikoCiscoIosPlugin(BasePlugin):
    """Netmiko plugin for Cisco IOS devices."""

    AAA_AUTH_ERROR_MESSAGE = 'AAA authorization failed'

    @staticmethod
    def commands(vrf=None) -> list[str]:
        if vrf:
            # VRF aware commands
            if vrf == 'default':
                # Default VRF is blank
                return [
                    'show ip arp',
                    'show ip protocols',
                    'show ip route',
                    'show ipv6 nd on-link prefix',
                    'show ipv6 neighbors',
                    'show ipv6 route',
                ]
            return [
                f'show ip arp vrf {vrf}',
                f'show ip bgp vpnv4 vrf {vrf} neighbors',
                f'show ip bgp vpnv6 unicast vrf {vrf} neighbors',
                f'show ip protocols vrf {vrf}',
                f'show ip route vrf {vrf}',
                f'show ipv6 nd on-link prefix vrf {vrf}',
                f'show ipv6 neighbors vrf {vrf}',
                f'show ipv6 route vrf {vrf}',
                # f'show clns {pid} is-neighbors detail'
            ]

        # Standard commands
        return [
            'show aaa servers detailed',
            'show aaa servers',
            'show ap cdp neighbors',
            'show ap config general',
            'show ap image',
            'show ap summary',
            'show authentication sessions',
            'show bgp ipv6 unicast neighbors',
            'show boot',
            'show cdp neighbors detail',
            'show clns interface',
            'show clns is-neighbors detail',
            'show clns protocol',
            'show device-tracking database',
            'show dot1x all',
            'show eigrp address-family ipv4 interfaces detail',
            'show eigrp address-family ipv4 neighbors detail',
            'show eigrp address-family ipv4 vrf * interfaces detail',
            'show eigrp address-family ipv4 vrf * neighbors detail',
            'show eigrp address-family ipv6 interfaces detail',
            'show eigrp address-family ipv6 neighbors detail',
            'show eigrp address-family ipv6 vrf * interfaces detail',
            'show eigrp address-family ipv6 vrf * neighbors detail',
            'show environment fan',
            'show environment power all',
            'show environment summary',
            'show environment temperature',
            'show errdisable detect',
            'show errdisable recovery',
            'show etherchannel summary',
            'show glbp',
            'show install active',
            'show interface summary',
            'show interfaces status err-disabled',
            'show interfaces status',
            'show interfaces switchport',
            'show interfaces trunk',
            'show interfaces',
            'show inventory',
            'show ip bgp neighbors',
            'show ip bgp template peer-policy',
            'show ip bgp template peer-session',
            'show ip eigrp interfaces detail',
            'show ip eigrp neighbors detail',
            'show ip eigrp vrf * interfaces detail',
            'show ip eigrp vrf * neighbors detail',
            'show ip interface',
            'show ip ospf interface',
            'show ip ospf neighbor',
            'show ip ospf',
            'show ip ssh',
            'show ipv6 eigrp interfaces detail',
            'show ipv6 eigrp interfaces detail',
            'show ipv6 eigrp neighbors detail',
            'show ipv6 eigrp neighbors detail',
            'show ipv6 interface',
            'show ipv6 ospf interface',
            'show ipv6 ospf neighbor detail',
            'show ipv6 ospf virtual-links',
            'show ipv6 ospf',
            'show isis hostname',
            'show isis neighbors detail',
            'show isis neighbors',
            'show license status',
            'show license summary',
            'show lldp neighbors detail',
            'show logging last 200',
            'show mac address-table dynamic',
            'show ntp associations',
            'show ospfv3 ipv4 interface',
            'show ospfv3 ipv4 neighbor detail',
            'show ospfv3 ipv4 virtual-links',
            'show ospfv3 ipv6 interface',
            'show ospfv3 ipv6 neighbor detail',
            'show ospfv3 ipv6 virtual-links',
            'show ospfv3',
            'show platform',
            'show radius server-group all',
            'show redundancy states',
            'show redundancy',
            'show running-config',
            'show spanning-tree root',
            'show spanning-tree summary',
            'show spanning-tree',
            'show standby all',
            'show standby',
            'show switch stack-ports',
            'show switch',
            'show version',
            'show vlan',
            'show vrf',
            'show vrrp all',
            'show vrrp detail',
            'show vtp status',
            'show wlan sum',
        ]

    def collect(self, task: Task) -> dict[str, dict]:
        host = task.host
        netmiko_device_type = host.data.get('netmiko_device_type')
        raw_payload: dict[str, str] = {}
        parsed_payload: dict[str, list] = {}

        try:
            # Running Standard commands
            for cmd in self.commands():
                retries = 0
                while retries < self.max_retries:
                    raw_output, parsed_output = self.run_netmiko_cmd(task, netmiko_device_type, cmd)
                    if raw_output is not None and self.AAA_AUTH_ERROR_MESSAGE not in raw_output:
                        raw_payload[cmd] = raw_output
                        if parsed_output:
                            parsed_payload[cmd] = parsed_output
                        break
                    logging.error(
                        'Retrying command %s on %s due to AAA authorization error',
                        cmd,
                        self.host_name,
                    )
                    retries += 1

            # Running VRF aware commands
            vrfs = ['default'] + [vrf['name'] for vrf in parsed_payload.get('show vrf', [])]
            for vrf in vrfs:
                for cmd in self.commands(vrf=vrf):
                    retries = 0
                    while retries < self.max_retries:
                        raw_text, parsed_text = self.run_netmiko_cmd(task, netmiko_device_type, cmd)
                        if raw_text is not None and self.AAA_AUTH_ERROR_MESSAGE not in raw_text:
                            raw_payload[cmd] = raw_text
                            if parsed_text:
                                parsed_payload[cmd] = parsed_text
                            break
                        logging.error(
                            'Retrying command %s on %s due to AAA authorization error',
                            cmd,
                            self.host_name,
                        )
                        retries += 1

        except Exception:
            logging.error('Stopping collection on %s due to error', self.host_name)

        # Return raw_payload
        if not raw_payload:
            raise RuntimeError(f'No data collected for host {host.name}')
        return {'raw_outputs': raw_payload, 'parsed_outputs': parsed_payload}
