"""Test the Windows service sharing contract without an adapter."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if sys.platform == 'win32':
    import shared_gatt as gatt


@unittest.skipUnless(sys.platform == 'win32', 'requires PyWinRT')
class SharingTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        ok = gatt.GattCommunicationStatus.SUCCESS
        self.channel = Mock()
        self.channel.read_value_with_cache_mode_async = AsyncMock(
            return_value=SimpleNamespace(status=ok, value=bytes(20)))
        self.channel.write_value_with_result_and_option_async = AsyncMock(
            return_value=SimpleNamespace(status=ok))
        self.service = Mock()
        self.service.open_async = AsyncMock(return_value=gatt.GattOpenStatus.SUCCESS)
        self.discover = AsyncMock(return_value=SimpleNamespace(
            status=ok, characteristics=[self.channel]))
        self.service.get_characteristics_for_uuid_with_cache_mode_async = self.discover
        self.device = Mock()
        self.device.get_gatt_services_for_uuid_with_cache_mode_async = AsyncMock(
            return_value=SimpleNamespace(status=ok, services=[self.service]))
        factory = self.enterContext(patch.object(gatt, "BluetoothLEDevice"))
        factory.from_bluetooth_address_async = AsyncMock(return_value=self.device)

    async def test_shared_read_only_telemetry(self):
        async with gatt.SharedGatt("00:00:00:00:00:00", gatt.LIVE) as client:
            self.service.open_async.assert_awaited_once_with(gatt.GattSharingMode.SHARED_READ_AND_WRITE)
            self.discover.assert_awaited_once_with(gatt.UUID(gatt.LIVE), gatt.UNCACHED)
            self.assertEqual(await client.read_gatt_char(gatt.LIVE), bytes(20))
            with self.assertRaises(ValueError):
                await client.write_gatt_char(gatt.AI_UUID, bytes(4), response=True)
        self.service.close.assert_called_once()
        self.device.close.assert_called_once()

    async def test_conflict_does_not_fall_back_to_exclusive(self):
        self.service.open_async.return_value = gatt.GattOpenStatus.SHARING_VIOLATION
        with self.assertRaisesRegex(ConnectionError, "SHARING_VIOLATION"):
            async with gatt.SharedGatt("00:00:00:00:00:00"):
                self.fail()
        self.discover.assert_not_called()
        self.service.close.assert_called_once()
        self.device.close.assert_called_once()

    async def test_ai_writes_require_ack_and_stay_on_ai_channel(self):
        async with gatt.SharedGatt("00:00:00:00:00:00") as client:
            with self.assertRaises(ValueError):
                await client.read_gatt_char(gatt.LIVE)
            with self.assertRaises(ValueError):
                await client.write_gatt_char(gatt.AI_UUID, bytes(4), response=False)
            await client.write_gatt_char(gatt.AI_UUID, bytes((1, 9, 0, 0)), response=True)
            write = self.channel.write_value_with_result_and_option_async
            write.assert_awaited_once()
            self.assertEqual(bytes(write.await_args.args[0]), bytes((1, 9, 0, 0)))
            self.assertEqual(write.await_args.args[1], gatt.GattWriteOption.WRITE_WITH_RESPONSE)
