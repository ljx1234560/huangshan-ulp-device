"""One real device-API chat and one real image job, in an isolated data directory."""
import argparse
import hashlib
import io
import json
from dataclasses import replace
from pathlib import Path
from secrets import token_urlsafe
import tempfile
import time

from dotenv import load_dotenv
from fastapi.testclient import TestClient
from PIL import Image

from velapet_backend.config import Settings
from velapet_backend.default_pets import render_pet
from velapet_backend.main import create_app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    load_dotenv(args.env_file, override=True)
    cfg = Settings.from_env()
    if not cfg.ark_api_key or not cfg.deepseek_api_key:
        raise SystemExit("The local env needs both ARK_API_KEY and DEEPSEEK_API_KEY.")
    args.output.mkdir(parents=True, exist_ok=True)
    device = "product-ai-smoke"
    token = token_urlsafe(24)
    headers = {"X-VelaPet-Token": token}
    query = {"device_id": device}
    trace = {"chat_model": cfg.deepseek_chat_model, "image_model": cfg.seedream_model}
    with tempfile.TemporaryDirectory(prefix="velapet-product-ai-") as tmp:
        cfg = replace(cfg, host="127.0.0.1", data_root=Path(tmp),
                      device_tokens=frozenset({token}), chat_provider="deepseek",
                      image_provider="seedream", image_generation_enabled=True)
        with TestClient(create_app(cfg)) as client:
            chat = client.post("/api/v1/chat", headers=headers, json={
                "device_id": device, "prompt_type": "custom", "max_chars": 50,
                "message": "今天有点累，可以陪我说句话吗？",
                "context": {"pet_name": "伏伏", "current_skin": "star_purple"},
            })
            chat.raise_for_status()
            reply = chat.json()
            trace["chat"] = {"http": chat.status_code, "source": reply["source"],
                             "error": reply["error_code"], "reply": reply["reply"]}
            print(json.dumps({"chat": trace["chat"]}, ensure_ascii=False), flush=True)
            response = client.post("/api/v1/pet-assets/jobs", headers=headers, files={
                "file": ("reference.png", render_pet("nova-cat", "home"), "image/png"),
            }, data={**query, "idempotency_key": "live-once"})
            response.raise_for_status()
            job = response.json()
            trace["image"] = {"submission_http": response.status_code, "states": [job["status"]]}
            deadline = time.monotonic() + 130
            while job["status"] not in {"succeeded", "failed"} and time.monotonic() < deadline:
                time.sleep(1)
                polled = client.get("/api/v1/pet-assets/jobs/" + job["job_id"],
                                    headers=headers, params=query)
                polled.raise_for_status()
                job = polled.json()
                if job["status"] != trace["image"]["states"][-1]:
                    trace["image"]["states"].append(job["status"])
            trace["image"].update(status=job["status"], error=job["error_code"])
            artifacts = []
            if job["status"] == "succeeded":
                for asset in job["artifacts"]:
                    downloaded = client.get(asset["download_url"], headers=headers, params=query)
                    downloaded.raise_for_status()
                    raw = downloaded.content
                    assert len(raw) == asset["byte_size"]
                    assert hashlib.sha256(raw).hexdigest() == asset["sha256"]
                    with Image.open(io.BytesIO(raw)) as picture:
                        picture.load()
                        assert picture.format == "PNG"
                        assert picture.size == (asset["width"], asset["height"])
                    (args.output / (asset["kind"] + ".png")).write_bytes(raw)
                    artifacts.append({key: asset[key] for key in ("kind", "width", "height", "sha256")})
            trace["image"]["artifacts"] = artifacts
    (args.output / "report.json").write_text(json.dumps(trace, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(trace, ensure_ascii=False), flush=True)
    return 0 if trace["chat"]["source"] == "deepseek" and len(artifacts) == 3 else 1


if __name__ == "__main__":
    raise SystemExit(main())
