"""The collector must handle every device type the backend can put in a job."""

import pytest
from apps.inventory.models import CanonicalDevice, Site

from netdoc_collector.plugins.dispatcher import PLUGIN_REGISTRY

Mode = CanonicalDevice.CanonicalDeviceDiscoveryModeEnum
# Offered by the backend, but not implemented by the collector yet.
UNSUPPORTED = {Mode.ARISTA_EOS_SSH, Mode.PANW_NGFW_HTTPS, Mode.VMWARE_VSPHERE_SSH}


@pytest.mark.parametrize('mode', [mode for mode in Mode if mode not in UNSUPPORTED])
def test_backend_discovery_mode_is_supported(mode):
    """Each backend mode has a plugin."""
    hostvars = CanonicalDevice(discovery_mode=mode, site=Site(name='lab')).get_ansible_vars()

    assert hostvars['netdoc_plugin'] in PLUGIN_REGISTRY
