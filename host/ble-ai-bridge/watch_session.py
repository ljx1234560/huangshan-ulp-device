"""One shared Windows GATT session for loopback chat and button-triggered ASR."""
import argparse
import asyncio
from contextlib import suppress
import os
from pathlib import Path
import sys
import time

from shared_gatt import SharedGatt
from web_admin import preview
from current_bridge import AI_UUID, FRAME_BYTES, deliver, make_frame, parse_frame, read_request
from current_bridge import call_backend


def log(state, **fields):
    print(time.strftime("%F %T"), "BLE_AI_CURRENT", "state=" + state,
          *(f"{k}={v}" for k, v in fields.items()), flush=True)


async def serve(client, args, session):
    first = await asyncio.wait_for(client.read_gatt_char(AI_UUID, use_cached=False), 8)
    if len(first) != FRAME_BYTES:
        raise ValueError("Unexpected AI frame length")
    log("CONNECTED", session=session, bytes=len(first))
    if not getattr(args, "voice_port", None):
        return await poll(client, args, session)
    from voice_session import VoiceSession
    voice = VoiceSession(args.voice_port, args.model, log)
    listener = asyncio.create_task(voice.run())
    try:
        return await poll(client, args, session, voice)
    finally:
        listener.cancel()
        with suppress(asyncio.CancelledError):
            await listener


async def poll(client, args, session, voice=None):
    previous = None
    reads = 0
    last = time.monotonic()
    while client.is_connected and not (args.control / "stop").exists():
        packet = await asyncio.wait_for(client.read_gatt_char(AI_UUID, use_cached=False), 8)
        if len(packet) != FRAME_BYTES:
            raise ValueError("Unexpected AI frame length")
        reads += 1
        frame = parse_frame(packet)
        if voice and (frame is None or frame[0] == 0):
            await voice.flush(client, AI_UUID)
        if args.window:
            ready = not voice or (voice.ready and not voice.recording.is_set())
            idle = ready and (frame is None or frame[0] == 0)
            args.window.state = "online" if idle else "busy"
            if args.window.take(idle):
                return True
        live = (args.control / "live").exists()
        if time.monotonic() - last >= 30:
            log("HEARTBEAT", session=session, reads=reads, mode="backend" if live else "fixed")
            last = time.monotonic()
        if frame and frame[0] == 1 and previous != frame[1]:
            previous = seq = frame[1]
            log("REQUEST", sequence=seq, session=session)
            try:
                kind, message = await asyncio.wait_for(read_request(client, seq, frame[2]), 10)
                if live:
                    reply, fallback = await asyncio.to_thread(
                        call_backend, f"http://127.0.0.1:{args.port}",
                        os.environ["VELAPET_DEVICE_TOKEN"], kind, message, 28,
                        on_source=lambda provider: log("BACKEND", sequence=seq, source=provider))
                    source = "local_fallback" if fallback else "cloud"
                else:
                    reply, fallback, source = b"BLE OK", True, "fixed_test"
                if not client.is_connected:
                    return
                await asyncio.wait_for(deliver(client, seq, reply, fallback), 6)
                log("DELIVERED", sequence=seq, source=source, bytes=len(reply), session=session)
            except Exception as exc:
                log("ERROR", sequence=seq, error=type(exc).__name__)
                await asyncio.wait_for(client.write_gatt_char(
                    AI_UUID, make_frame(4, seq), response=True), 5)
        await asyncio.sleep(0.35)


async def main(args):
    if args.voice_port:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "local-asr"))
        from voice_session import load_model
        args.model = await asyncio.to_thread(load_model, args.model_root)
        log("MODEL_READY", offline=1)
    session = 0
    while not (args.control / "stop").exists():
        try:
            async with SharedGatt(args.address) as client:
                session += 1
                join = await serve(client, args, session)
            log("DISCONNECTED", session=session)
            if join:
                await args.window.wait_for_browser(args.control / "stop")
                continue
        except Exception as exc:
            log("RETRY", session=session, error=type(exc).__name__,
                conflict=int(isinstance(exc, ConnectionError) and str(exc) == "SHARING_VIOLATION"))
        if args.window:
            args.window.state = "offline"
            args.window.requested.clear()
        await asyncio.sleep(3)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--address", required=True)
    parser.add_argument("--control", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--voice-port", help="Verified CH340 debug port for watch audio")
    parser.add_argument("--model-root", type=Path, default=Path("test-results/local-asr-model"))
    parser.add_argument("--admin-port", type=int, help="Optional loopback admin preview for guided pairing")
    args = parser.parse_args()
    args.control.mkdir(parents=True, exist_ok=True)
    with preview(args.admin_port) as args.window:
        asyncio.run(main(args))
