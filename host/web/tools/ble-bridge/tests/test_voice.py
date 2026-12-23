import asyncio
from threading import Event
from zlib import crc32

import pytest

from velapet_bridge import voice
from velapet_bridge.chat import ChatBridgeRunner, LocalTransportProbe
from velapet_bridge.protocol import Message, MessageType, NACK, Reassembler, decode_frame, encode_json


class Watch:
    """Receiver fixture implementing the v1 rules needed by these sender tests."""

    def __init__(self, *, frame_size=182, capability=True, inject_loss=False,
                 interrupt=False, replace_on_data=False):
        self.max_frame_size = frame_size
        self.capability = capability
        self.inject_loss = inject_loss
        self.interrupt = interrupt
        self.replace_on_data = replace_on_data
        self.inbox = asyncio.Queue()
        self.assembly = Reassembler()
        self.writes = []
        self.commands = []
        self.replies = []
        self.played = []
        self.stopped = []
        self.response_cache = {}
        self.data = bytearray()
        self.current = None
        self.queued = None
        self._lost_fragment = None
        self._nack_sent = False
        self._lost_ack = False
        self._busy = False

    async def connect(self):
        pass

    async def disconnect(self):
        pass

    async def protocol_info(self):
        caps = ["ai_chat_v1"]
        if self.capability:
            caps.append("ai_audio_v1")
        return {"version": 1, "capabilities": caps, "maxAudioBytes": 64000}

    async def device_info(self):
        return {"serialNumber": "fixture-watch"}

    async def chat_messages(self):
        while (item := await self.inbox.get()) is not None:
            yield item

    def request(self, number):
        self.current = number
        if self.queued is not None:
            request, sequence, pcm = self.queued
            self.stopped.append(request)
            self.status(sequence, request, MessageType.AUDIO_COMMIT, voice.Status.STOPPED, len(pcm))
            self.queued = None
            self._busy = True
        self.inbox.put_nowait(Message(MessageType.CHAT_REQUEST, 7, number, 0,
                                      encode_json({"request_id": number, "body": {"prompt_type": "greeting"}})))

    def status(self, sequence, request, kind, status, offset):
        self.inbox.put_nowait(Message(MessageType.AUDIO_STATUS, 7, sequence, 0,
                                      voice.STATUS.pack(request, offset, kind, status)))

    async def send_chat_frames(self, frames):
        for raw in frames:
            frame = decode_frame(raw)
            assert len(raw) <= self.max_frame_size
            self.writes.append(raw)
            if (self.inject_loss and self._lost_fragment is None
                    and frame.message_type == MessageType.AUDIO_DATA and frame.fragment_index == 1):
                self._lost_fragment = (frame.sequence, raw)
                continue
            if (self._lost_fragment and not self._nack_sent and frame.sequence == self._lost_fragment[0]
                    and frame.fragment_index + 1 == frame.fragment_count):
                self.inbox.put_nowait(Message(MessageType.NACK, 7, frame.sequence, 0,
                                              NACK.pack(frame.sequence, 1, 4)))
                self._nack_sent = True
            message = self.assembly.add(frame)
            if message is not None:
                self.accept(message)

    def accept(self, message):
        kind, sequence = message.message_type, message.sequence
        if kind == MessageType.CHAT_RESULT:
            self.replies.append(sequence)
            return
        assert 0x8000 <= sequence <= 0xFFFF
        request, = voice.REQUEST_ID.unpack_from(message.payload)
        self.commands.append((kind, sequence, request))
        if sequence in self.response_cache:
            payload, response = self.response_cache[sequence]
            assert message.payload == payload
            self.status(sequence, request, kind, *response)
            return
        assert request == self.current
        if kind == MessageType.AUDIO_BEGIN:
            assert request in self.replies
            if self._busy:
                self._busy = False
                self.status(sequence, request, kind, voice.Status.BUSY, 0)
                return
            _, self.size, self.crc, format_id = voice.BEGIN.unpack(message.payload)
            assert format_id == 1
            self.data.clear()
            response = (voice.Status.ACCEPTED, 0)
        elif kind == MessageType.AUDIO_DATA:
            _, offset = voice.DATA.unpack_from(message.payload)
            assert offset == len(self.data)
            self.data.extend(message.payload[voice.DATA.size:])
            response = (voice.Status.ACCEPTED, len(self.data))
            if self.replace_on_data and request == 1:
                self.request(2)
        else:
            assert kind == MessageType.AUDIO_COMMIT
            pcm = bytes(self.data)
            assert (len(pcm), crc32(pcm)) == (self.size, self.crc)
            response = (voice.Status.QUEUED, self.size)
            if self.interrupt and request == 1:
                self.queued = (request, sequence, pcm)
            else:
                self.played.append((request, pcm))
                if self.inject_loss and not self._lost_ack:
                    self._lost_ack = True
                    self.response_cache[sequence] = (message.payload, (voice.Status.PLAYED, self.size))
                    return
                self.status(sequence, request, kind, *response)
                response = (voice.Status.PLAYED, self.size)
        self.response_cache[sequence] = (message.payload, response)
        self.status(sequence, request, kind, *response)


async def wait_for(condition):
    async with asyncio.timeout(5):
        while not condition():
            await asyncio.sleep(0.005)


async def exercise(watch, renderer, scenario):
    runner = ChatBridgeRunner(watch, LocalTransportProbe(voice=True), "fixture-watch", renderer)
    task = asyncio.create_task(runner.serve())
    try:
        await scenario()
    finally:
        watch.inbox.put_nowait(None)
        await task


def test_fragment_nack_and_lost_commit_status(monkeypatch):
    monkeypatch.setattr(voice, "ACK_TIMEOUT", 0.05)
    pcm = b"\x01\x00\xff\xff" * 650
    watch = Watch(inject_loss=True)

    async def scenario():
        watch.request(1)
        await wait_for(lambda: sum(kind == MessageType.AUDIO_COMMIT for kind, _, _ in watch.commands) == 2)
        assert watch.played == [(1, pcm)]
        _, original = watch._lost_fragment
        assert watch.writes.count(original) == 2
        assert any(decode_frame(raw).fragment_count == 7 for raw in watch.writes
                   if decode_frame(raw).message_type == MessageType.AUDIO_DATA)

    asyncio.run(exercise(watch, lambda _: pcm, scenario))


def test_new_reply_after_stop_and_busy(caplog):
    pcm = b"\x01\x00" * 800
    watch = Watch(interrupt=True, frame_size=82)

    async def scenario():
        watch.request(1)
        await wait_for(lambda: watch.queued is not None)
        watch.request(2)
        await wait_for(lambda: bool(watch.played) and "audio PLAYED" in caplog.text)
        assert watch.stopped == [1]
        assert watch.played == [(2, pcm)]
        begins = [seq for kind, seq, request in watch.commands if kind == MessageType.AUDIO_BEGIN and request == 2]
        assert len(begins) == 2 and begins[1] > begins[0]
        assert "audio STOPPED session=7 request=1" in caplog.text

    caplog.set_level("INFO", logger=voice.__name__)
    asyncio.run(exercise(watch, lambda _: pcm, scenario))


def test_new_request_discards_in_flight_synthesis():
    started, release = Event(), Event()
    pcm = b"\x01\x00" * 800
    watch = Watch()

    def render(_):
        if not started.is_set():
            started.set()
            assert release.wait(5)
        return pcm

    async def scenario():
        try:
            watch.request(1)
            await wait_for(started.is_set)
            watch.request(2)
            await wait_for(lambda: bool(watch.played))
            assert watch.played == [(2, pcm)]
            assert all(request == 2 for _, _, request in watch.commands)
        finally:
            release.set()

    asyncio.run(exercise(watch, render, scenario))


def test_new_request_prevents_commit_of_partially_sent_audio():
    pcm = b"\x01\x00" * 800
    watch = Watch(replace_on_data=True)

    async def scenario():
        watch.request(1)
        await wait_for(lambda: bool(watch.played))
        assert watch.played == [(2, pcm)]
        first = [kind for kind, _, request in watch.commands if request == 1]
        assert first == [MessageType.AUDIO_BEGIN, MessageType.AUDIO_DATA]

    asyncio.run(exercise(watch, lambda _: pcm, scenario))


@pytest.mark.parametrize("capability,frame", [(False, 182), (True, 20)])
def test_missing_capability_or_small_frame_keeps_text(capability, frame):
    watch = Watch(capability=capability, frame_size=frame)

    async def scenario():
        watch.request(1)
        await wait_for(lambda: bool(watch.replies))
        assert not watch.commands

    def unused(_):
        pytest.fail("synthesis should be disabled")

    asyncio.run(exercise(watch, unused, scenario))
