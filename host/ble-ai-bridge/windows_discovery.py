"""Request Windows BLE discovery without connecting or selecting a device."""
from contextlib import contextmanager


@contextmanager
def windows_discovery(enabled):
    """Request Windows BLE endpoint discovery without opening a GATT client."""
    if not enabled:
        yield
        return

    from winrt.windows.devices.bluetooth import BluetoothLEDevice
    from winrt.windows.devices.enumeration import DeviceInformation, DeviceInformationKind

    endpoints = DeviceInformation.create_watcher(
        BluetoothLEDevice.get_device_selector_from_pairing_state(False),
        ["System.Devices.Aep.IsPresent", "System.Devices.Aep.Bluetooth.Le.IsConnectable"],
        DeviceInformationKind.ASSOCIATION_ENDPOINT,
    )
    # DeviceWatcher requires handlers before Start. Cached endpoints are not
    # evidence of an on-air packet. Use only AdvertisementWatcher for PASS.
    def ignore(sender, event):
        pass

    added = endpoints.add_added(ignore)
    updated = endpoints.add_updated(ignore)
    removed = endpoints.add_removed(ignore)
    try:
        endpoints.start()
        yield
    finally:
        endpoints.stop()
        endpoints.remove_added(added)
        endpoints.remove_updated(updated)
        endpoints.remove_removed(removed)
