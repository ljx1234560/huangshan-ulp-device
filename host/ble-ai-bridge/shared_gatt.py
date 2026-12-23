"""One Windows GATT service opened explicitly for sharing with Chromium."""
import asyncio
from uuid import UUID

from winrt.windows.devices.bluetooth import (
    BluetoothAddressType, BluetoothCacheMode, BluetoothLEDevice, BluetoothConnectionStatus,
)
from winrt.windows.devices.bluetooth.genericattributeprofile import (
    GattCommunicationStatus, GattOpenStatus, GattSharingMode, GattWriteOption,
)
from winrt.windows.storage.streams import Buffer

from current_bridge import AI_UUID

SERVICE = UUID("01000000-0000-0000-0074-6550616c6556")
LIVE = "04000000-0000-0000-0074-6550616c6556"
UNCACHED = BluetoothCacheMode.UNCACHED


def checked(result):
    if result.status != GattCommunicationStatus.SUCCESS:
        raise ConnectionError(result.status.name)
    return result


class SharedGatt:
    """Small subset used by watch_session. Acquire the shared lease *before*
    enumerating characteristics, otherwise Windows can open it exclusively.
    No service or characteristic objects survive a reconnect.
    """

    def __init__(self, address, characteristic=AI_UUID):
        if characteristic not in (AI_UUID, LIVE):
            raise ValueError("Unknown watch channel")
        self.address = int(address.replace(":", ""), 16)
        self.uuid = characteristic
        self.device = self.service = self.channel = None

    async def _open(self):
        self.device = await BluetoothLEDevice.from_bluetooth_address_async(
            self.address, BluetoothAddressType.PUBLIC)
        if self.device is None:
            raise ConnectionError("No watch")
        result = checked(await self.device.get_gatt_services_for_uuid_with_cache_mode_async(
            SERVICE, UNCACHED))
        if len(result.services) != 1:
            for item in result.services:
                item.close()
            raise ConnectionError("Expected one watch service")
        self.service = result.services[0]
        status = await self.service.open_async(GattSharingMode.SHARED_READ_AND_WRITE)
        if status != GattOpenStatus.SUCCESS:
            raise ConnectionError(status.name)
        result = checked(await self.service.get_characteristics_for_uuid_with_cache_mode_async(
            UUID(self.uuid), UNCACHED))
        if len(result.characteristics) != 1:
            raise ConnectionError("Expected one watch characteristic")
        self.channel = result.characteristics[0]

    async def __aenter__(self):
        try:
            await asyncio.wait_for(self._open(), 15)
            return self
        except BaseException:
            self.close()
            raise

    def close(self):
        self.channel = None
        if self.service is not None:
            self.service.close()
            self.service = None
        if self.device is not None:
            self.device.close()
            self.device = None

    async def __aexit__(self, *_):
        self.close()

    @property
    def is_connected(self):
        return (self.device is not None and
                self.device.connection_status == BluetoothConnectionStatus.CONNECTED)

    async def read_gatt_char(self, uuid, *, use_cached=False):
        if uuid != self.uuid or use_cached:
            raise ValueError("Unexpected read")
        return bytes(checked(await self.channel.read_value_with_cache_mode_async(UNCACHED)).value)

    async def write_gatt_char(self, uuid, data, *, response):
        if self.uuid != AI_UUID or uuid != AI_UUID or not response or not 4 <= len(data) <= 20:
            raise ValueError("Expected acknowledged AI frame")
        buf = Buffer(len(data))
        buf.length = buf.capacity
        with memoryview(buf) as view:
            view[:] = data
        checked(await self.channel.write_value_with_result_and_option_async(
            buf, GattWriteOption.WRITE_WITH_RESPONSE))
