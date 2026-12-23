"""Optional PCM reply sender over BLE Sync v1."""

from __future__ import annotations

import asyncio
import logging
import struct
from dataclasses import dataclass, field
from enum import IntEnum
from threading import Lock
from zlib import crc32

from .protocol import CRC, HEADER, NACK, Message, MessageType, ProtocolError, fragment_message


logger = logging.getLogger(__name__)
BEGIN = struct.Struct("<IIIB")
DATA = struct.Struct("<II")
REQUEST_ID = struct.Struct("<I")
STATUS = struct.Struct("<IIBB")
PCM_BYTES_PER_SECOND = 32000
MAX_PCM_BYTES = 10 * PCM_BYTES_PER_SECOND
ACK_TIMEOUT = 2.0
MAX_RETRANSMISSIONS = 3
MIN_FRAME_SIZE = 82
MAX_FRAME_SIZE = 182


class Status(IntEnum):
    ACCEPTED = 0
    QUEUED = 1
    PLAYED = 2
    BUSY = 3
    STALE = 4
    INVALID = 5
    OFFSET_MISMATCH = 6
    INTEGRITY_FAILED = 7
    STOPPED = 8
    PLAY_FAILED = 9


TERMINAL = (Status.PLAYED, Status.STOPPED, Status.PLAY_FAILED)


class KokoroReply:
    def __init__(self):
        self._model = None
        self._lock = Lock()

    def __call__(self, reply: str) -> bytes:
        # Cancellation can leave an inference running in its worker thread.
        with self._lock:
            if self._model is None:
                from pet_voice import PetSpeech

                self._model = PetSpeech()
            return self._model.render("mint-rabbit", reply, raw_pcm=True)


@dataclass
class _Command:
    session: int
    sequence: int
    request: int
    kind: MessageType
    feedback: asyncio.Queue = field(default_factory=lambda: asyncio.Queue(maxsize=256))


@dataclass
class _Playback:
    request: int
    size: int
    expiry: asyncio.TimerHandle | None = None


def negotiated_pcm_bytes(info: dict, frame_size: int) -> int:
    maximum = info.get("maxAudioBytes")
    if ("ai_audio_v1" in info.get("capabilities", ()) and frame_size >= MIN_FRAME_SIZE
            and type(maximum) is int and 2 <= maximum <= MAX_PCM_BYTES and maximum % 2 == 0):
        return maximum
    return 0


class AudioReplySender:
    def __init__(self, transport, renderer, maximum: int):
        self.transport = transport
        self.renderer = renderer
        self.maximum = maximum
        self._sequence = 0x8000
        self._command: _Command | None = None
        self._job: asyncio.Task | None = None
        self._playing: dict[tuple[int, int], _Playback] = {}

    def start(self, session: int, request: int, reply: str) -> None:
        self._job = asyncio.create_task(self._transfer(session, request, reply))

    async def cancel(self) -> None:
        if self._job is not None:
            self._job.cancel()
            await asyncio.gather(self._job, return_exceptions=True)
            self._job = None

    async def close(self) -> None:
        await self.cancel()
        for key in list(self._playing):
            self._forget_playback(key)

    def _forget_playback(self, key: tuple[int, int]) -> None:
        playback = self._playing.pop(key, None)
        if playback is not None and playback.expiry is not None:
            playback.expiry.cancel()

    def _playback_timeout(self, key: tuple[int, int]) -> None:
        playback = self._playing[key]
        logger.warning("audio playback unconfirmed session=%d request=%d", key[0], playback.request)
        self._forget_playback(key)

    def handle(self, message: Message) -> bool:
        pending = self._command
        if message.message_type == MessageType.NACK:
            if len(message.payload) != NACK.size:
                return False
            sequence, index, error = NACK.unpack(message.payload)
            if pending is None or (message.session_id, sequence) != (pending.session, pending.sequence):
                return False
            if message.cursor == 0 and error in (3, 4) and not pending.feedback.full():
                pending.feedback.put_nowait(index)
            return True
        if message.message_type != MessageType.AUDIO_STATUS:
            return False
        if len(message.payload) != STATUS.size or message.cursor != 0:
            return True
        request, offset, kind, code = STATUS.unpack(message.payload)
        try:
            status = Status(code)
        except ValueError:
            return True
        key = (message.session_id, message.sequence)
        playback = self._playing.get(key)
        if (playback is not None and kind == MessageType.AUDIO_COMMIT and status in TERMINAL
                and (request, offset) == (playback.request, playback.size)):
            logger.info("audio %s session=%d request=%d bytes=%d", status.name, key[0], request, offset)
            self._forget_playback(key)
        if (pending is not None and key == (pending.session, pending.sequence)
                and (request, kind) == (pending.request, pending.kind) and not pending.feedback.full()):
            pending.feedback.put_nowait((status, offset))
        return True

    def _frames(self, kind: MessageType, session: int, payload: bytes) -> tuple[int, list[bytes]]:
        if self._sequence > 0xFFFF:
            raise ProtocolError("audio sequence exhausted for this connection")
        sequence = self._sequence
        self._sequence += 1
        size = min(MAX_FRAME_SIZE, self.transport.max_frame_size)
        if size < MIN_FRAME_SIZE:
            raise ProtocolError("negotiated frame is too short for audio")
        return sequence, fragment_message(kind, session, sequence, 0, payload, size)

    async def _exchange(self, kind: MessageType, session: int, request: int, payload: bytes,
                        *, playback_size: int = 0) -> tuple[Status, int]:
        sequence, frames = self._frames(kind, session, payload)
        pending = _Command(session, sequence, request, kind)
        self._command = pending
        attempts = [0] * len(frames)
        key = (session, sequence)
        if playback_size:
            self._playing[key] = _Playback(request, playback_size)

        async def retransmit(indices) -> None:
            original = []
            for index in indices:
                if attempts[index] >= MAX_RETRANSMISSIONS:
                    raise TimeoutError("audio fragment retry limit exceeded")
                attempts[index] += 1
                original.append(frames[index])
            logger.info("audio retry session=%d request=%d sequence=%d fragments=%d",
                        session, request, sequence, len(original))
            await self.transport.send_chat_frames(original)

        loop = asyncio.get_running_loop()
        try:
            await self.transport.send_chat_frames(frames)
            deadline = loop.time() + ACK_TIMEOUT
            while True:
                try:
                    feedback = await asyncio.wait_for(pending.feedback.get(), max(0, deadline - loop.time()))
                except TimeoutError:
                    await retransmit(range(len(frames)))
                    deadline = loop.time() + ACK_TIMEOUT
                    continue
                if isinstance(feedback, int):
                    if feedback < len(frames):
                        await retransmit([feedback])
                    continue
                status, offset = feedback
                if playback_size and status == Status.QUEUED and offset == playback_size:
                    playback = self._playing.get(key)
                    if playback is not None:
                        playback.expiry = loop.call_later(playback_size / PCM_BYTES_PER_SECOND + 5,
                                                          self._playback_timeout, key)
                else:
                    self._forget_playback(key)
                return status, offset
        except BaseException:
            self._forget_playback(key)
            raise
        finally:
            self._command = None

    async def _transfer(self, session: int, request: int, reply: str) -> None:
        try:
            pcm = await asyncio.to_thread(self.renderer, reply)
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            logger.warning("audio synthesis unavailable request=%d error=%s", request, type(exc).__name__)
            return
        if not pcm or len(pcm) % 2 or len(pcm) > self.maximum:
            logger.info("audio skipped request=%d bytes=%d limit=%d", request, len(pcm), self.maximum)
            return
        try:
            async with asyncio.timeout(60):
                await self._send_pcm(session, request, pcm)
        except (ProtocolError, TimeoutError, ConnectionError, OSError) as exc:
            logger.warning("audio transfer ended session=%d request=%d error=%s", session, request, exc)
            try:
                _, frames = self._frames(MessageType.AUDIO_ABORT, session, REQUEST_ID.pack(request))
                await asyncio.wait_for(self.transport.send_chat_frames(frames), ACK_TIMEOUT)
            except (ProtocolError, TimeoutError, ConnectionError, OSError):
                logger.debug("audio abort could not be sent session=%d request=%d", session, request)

    async def _send_pcm(self, session: int, request: int, pcm: bytes) -> None:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + 2
        begin = BEGIN.pack(request, len(pcm), crc32(pcm) & 0xFFFFFFFF, 1)
        while True:
            status, offset = await self._exchange(MessageType.AUDIO_BEGIN, session, request, begin)
            if status != Status.BUSY or loop.time() + 0.2 >= deadline:
                break
            await asyncio.sleep(0.2)
        if (status, offset) != (Status.ACCEPTED, 0):
            raise ProtocolError(f"AUDIO_BEGIN {status.name} offset={offset}")
        frame = min(MAX_FRAME_SIZE, self.transport.max_frame_size)
        chunk = min(1016, (255 * (frame - HEADER.size - CRC.size) - DATA.size) & ~1)
        if frame < MIN_FRAME_SIZE:
            raise ProtocolError("negotiated frame is too short for audio")
        for offset in range(0, len(pcm), chunk):
            block = pcm[offset:offset + chunk]
            status, next_offset = await self._exchange(MessageType.AUDIO_DATA, session, request,
                                                       DATA.pack(request, offset) + block)
            if (status, next_offset) != (Status.ACCEPTED, offset + len(block)):
                raise ProtocolError(f"AUDIO_DATA {status.name} offset={next_offset}")
        status, offset = await self._exchange(MessageType.AUDIO_COMMIT, session, request,
                                              REQUEST_ID.pack(request), playback_size=len(pcm))
        if offset != len(pcm) or status not in (Status.QUEUED, *TERMINAL):
            raise ProtocolError(f"AUDIO_COMMIT {status.name} offset={offset}")
        if status == Status.QUEUED:
            logger.info("audio QUEUED session=%d request=%d bytes=%d", session, request, len(pcm))
