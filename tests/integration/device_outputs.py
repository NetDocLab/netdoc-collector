"""Anonymized command outputs, one small set per platform.

Each set has at least one output that the NTC templates can parse. Platforms that run VRF-aware
commands also list one VRF, named "red".
"""

IOS_VERSION = """\
Cisco IOS Software, C800 Software (C800-UNIVERSALK9-M), Version 15.1(4)M, RELEASE SOFTWARE (fc1)
Technical Support: http://www.cisco.com/techsupport

router1 uptime is 2 weeks, 1 day, 3 hours, 5 minutes
System returned to ROM by power-on
System image file is "flash:c800-universalk9-mz.151-4.M.bin"

cisco 887VA (MPC8300) processor (revision 1.0) with 236544K/25600K bytes of memory.
Processor board ID TEST0000001

Configuration register is 0x2102
"""

IOS_VRF = """\
  Name                             Default RD            Protocols   Interfaces
  red                              65000:1               ipv4        Gi0/1
"""

NXOS_VRF = """\
VRF-Name: red, VRF-ID: 3, State: Up
    VPNID: unknown
    RD: 65000:1
    Max Routes: 0  Mid-Threshold: 0
    Table-ID: 0x00000003, AF: IPv4, Fwd-ID: 0x00000003, State: Up
"""

XR_VRF = """\
VRF red; RD 65000:1; VPN ID not set
VRF mode: Regular
Description not set
"""

HUAWEI_VRF = """\
 Total VPN-Instances configured : 1

  VPN-Instance Name               RD                    Address-family
  red                             65000:1               IPv4
"""

LINUX_VRF = """\
Name              Table
-----------------------
red               10
"""

ARP = """\
  IP ARP table
  IP Address       MAC Address       Type    Port
  --------------- ----------------- ------- ----
  192.0.2.1        001122-334455     dynamic 1
"""

COMWARE_VLAN = """\
Brief information about all VLANs:
Supported Minimum VLAN ID: 1
Supported Maximum VLAN ID: 4094
Default VLAN ID: 1
VLAN ID   Name                             Port
1         VLAN 0001                        GE1/0/1
"""

ARUBA_VLAN = """\

--------------------------------------------------------------------------------------------------
VLAN  Name                              Status  Reason                  Type      Interfaces
--------------------------------------------------------------------------------------------------
1     DEFAULT_VLAN_1                    up      ok                      default   1/1/1-1/1/4
"""

AWPLUS_ARP = """\
IP Address      LL Address      Interface        Port           Type
192.0.2.1       0011.2233.4455  vlan1            port1.0.1      dynamic
"""

# netdoc_plugin -> (netmiko_device_type, command with a parsable output, output, VRF command)
PLATFORMS = {
    'netmiko:allied_telesis:awplus:ssh': ('allied_telesis_awplus', 'show arp', AWPLUS_ARP, None),
    'netmiko:aruba:aoscx:ssh': ('aruba_aoscx', 'show vlan', ARUBA_VLAN, None),
    'netmiko:cisco:ios:ssh': ('cisco_ios', 'show vrf', IOS_VRF, 'show ip route vrf red'),
    'netmiko:cisco:ios:telnet': ('cisco_ios_telnet', 'show vrf', IOS_VRF, 'show ip route vrf red'),
    'netmiko:cisco:nxos:ssh': ('cisco_nxos', 'show vrf detail', NXOS_VRF, 'show ip arp vrf red'),
    'netmiko:cisco_xr:ssh': ('cisco_xr', 'show vrf all detail', XR_VRF, 'show route vrf red'),
    'netmiko:hp:comware:ssh': ('hp_comware', 'display vlan brief', COMWARE_VLAN, None),
    'netmiko:hp:procurve:ssh': ('hp_procurve', 'show arp', ARP, None),
    'netmiko:hp:procurve:telnet': ('hp_procurve_telnet', 'show arp', ARP, None),
    'netmiko:huawei:vrp:ssh': (
        'huawei_vrp',
        'display ip vpn-instance',
        HUAWEI_VRF,
        'display ip routing-table vpn-instance red verbose',
    ),
    'netmiko:linux::ssh': ('linux', 'ip vrf show', LINUX_VRF, 'ip route show vrf red'),
}
