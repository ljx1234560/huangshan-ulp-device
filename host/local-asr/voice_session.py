"""Button-triggered local ASR. Only the shared BLE poller writes GATT."""
import asyncio
import threading
import time

import serial
from serial.tools.list_ports import comports
from faster_whisper import WhisperModel

from device_asr import NoSpeechError, capture, receive_line, transcribe
from watch_voice import frames


def load_model(directory):
    return WhisperModel("base", device="cpu", compute_type="int8",
                        download_root=str(directory), local_files_only=True)


def open_board(name):
    devices = [p for p in comports() if p.device.upper() == name.upper()]
    if len(devices) != 1 or (devices[0].vid, devices[0].pid) != (0x1A86, 0x7523):
        raise serial.SerialException("Expected the selected CH340")
    port = serial.Serial(port=None, baudrate=1_000_000, timeout=0.5)
    port.port = name
    port.dtr = port.rts = False
    port.open()
    return port


def wait_status(port, prefix):
    deadline = time.monotonic() + 4
    while True:
        line = receive_line(port, deadline)
        if prefix in line:
            return line.split(prefix, 1)[1].split()[0]


class VoiceSession:
    def __init__(self, name, model, log):
        self.name, self.model, self.log = name, model, log
        self.outbox = asyncio.Queue(maxsize=1)
        self.recording = threading.Event()
        self.ready = False

    async def send(self, packets):
        sent = asyncio.get_running_loop().create_future()
        await self.outbox.put((packets, sent))
        await sent

    async def flush(self, client, uuid):
        if self.outbox.empty():
            return
        packets, sent = self.outbox.get_nowait()
        try:
            for packet in packets:
                await asyncio.wait_for(client.write_gatt_char(
                    uuid, packet, response=True), 5)
        except Exception as exc:
            sent.set_exception(exc)
        else:
            sent.set_result(None)

    async def listen(self, port):
        sequence = 0
        while True:
            self.ready = False
            await self.send([bytes((1, 9, 0, 0))])
            status = await asyncio.to_thread(wait_status, port, "[voice] host=")
            if status != "READY":
                raise RuntimeError("Watch not ready")
            self.log("VOICE_READY")
            self.recording.clear()
            self.ready = True
            sequence = (sequence + 1) % 256
            try:
                pcm = await asyncio.to_thread(capture, port, watch_button=True,
                                              reset_input=False, recording=self.recording)
                self.log("VOICE_CAPTURE", sequence=sequence, bytes=len(pcm))
                text = await asyncio.to_thread(transcribe, pcm, self.model)
                del pcm
                if not text:
                    raise NoSpeechError()
                packets = frames(text, sequence)
            except serial.SerialException:
                raise
            except Exception as exc:
                code = 1 if isinstance(exc, NoSpeechError) else 2
                self.log("VOICE_SKIPPED", sequence=sequence, reason=type(exc).__name__)
                await self.send([bytes((1, 10, 0, 1, code))])
                continue
            await self.send(packets)
            result = await asyncio.to_thread(wait_status, port, "[voice] transcript=")
            self.log("VOICE_RESULT", sequence=sequence, board=result,
                     bytes=len(text.encode("utf-8")))
            del text, packets

    async def run(self):
        while True:
            try:
                with open_board(self.name) as port:
                    await self.listen(port)
            except Exception as exc:
                self.ready = False
                self.log("VOICE_RETRY", reason=type(exc).__name__)
                await asyncio.sleep(4)
