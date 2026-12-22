import asyncio
import base64
import hashlib
import io
import json
import threading
import time

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from velapet_backend.config import Settings
from velapet_backend.main import create_app
from velapet_backend.models import ChatRequest
from velapet_backend.provider import ChatProviderClient
from velapet_backend.store import Store
from velapet_backend.images import seedream_image
from velapet_backend.image_provider import SeedreamProviderClient


def picture(color="orange"):
    out = io.BytesIO()
    Image.new("RGB", (320, 180), color).save(out, format="PNG")
    return out.getvalue()


def make_client(tmp_path, **kwargs):
    return TestClient(create_app(Settings(data_root=tmp_path, **kwargs)))


def submit(client, raw=None, key="request-1", device="test", headers=None):
    return client.post("/api/v1/pet-assets/jobs", files={"file": ("pet.png", raw or picture(), "image/png")},
                       data={"device_id": device, "idempotency_key": key}, headers=headers)


def wait_job(client, jid, headers=None):
    deadline = time.monotonic() + 4
    while time.monotonic() < deadline:
        response = client.get(f"/api/v1/pet-assets/jobs/{jid}",
                              params={"device_id": "test"}, headers=headers)
        assert response.status_code == 200
        if response.json()["status"] in {"succeeded", "failed"}:
            return response
        time.sleep(0.01)
    pytest.fail(f"image job {jid} did not finish")


def test_chat_history_is_bounded_persistent_and_deletable(tmp_path):
    with make_client(tmp_path) as client:
        body = {"device_id": "test", "prompt_type": "custom", "message": "我叫小明", "context": {}}
        first = client.post("/api/v1/chat", json=body).json()
        cid = first["conversation_id"]
        body["conversation_id"] = cid
        for i in range(8):
            body["message"] = str(i)
            assert client.post("/api/v1/chat", json=body).status_code == 200
        with client.app.state.settings.data_root.joinpath("velapet.sqlite3").open("rb") as stream:
            assert stream.read(6) == b"SQLite"
        store = Store(tmp_path)
        from velapet_backend.store import owner_key
        history = store.history(cid, owner_key(None, "test"), "nova")
        assert len(history) == 12
        assert history[-2]["content"] == "7"
        body["device_id"] = "other"
        assert client.post("/api/v1/chat", json=body).status_code == 404
        body["device_id"] = "test"
        body["persona_id"] = "spark"
        assert client.post("/api/v1/chat", json=body).status_code == 404
        assert client.delete(f"/api/v1/conversations/{cid}", params={"device_id": "test"}).status_code == 200
        assert store.history(cid, owner_key(None, "test"), "nova") == []


def test_provider_receives_persona_and_history():
    def handler(request):
        payload = json.loads(request.content)
        assert "活泼" in payload["messages"][0]["content"]
        assert "小白" in payload["messages"][0]["content"]
        assert payload["messages"][1] == {"role": "user", "content": "我叫小明"}
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"reply":"记住啦，小明！","intent":"chat","emotion":"cheerful"}'}}]})

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            provider = ChatProviderClient(Settings(chat_provider="deepseek", deepseek_api_key="test-only"), http)
            result = await provider.generate_reply(
                ChatRequest(device_id="test", persona_id="spark", context={"pet_name": "小白"}),
                [{"role": "user", "content": "我叫小明"}])
            assert "小明" in result.reply
    asyncio.run(run())


@pytest.mark.parametrize(("skin_id", "title", "trait"), [
    ("default", "伏伏 · 日常", "日常伙伴"),
    ("sport_blue", "伏伏 · 晨跑", "并肩跑的搭档"),
    ("flame_red", "伏伏 · 火花", "应援搭档"),
    ("star_purple", "伏伏 · 星夜", "提着星灯"),
    ("rainbow", "伏伏 · 泡泡", "小泡泡"),
    ("ai_20261201123000", "伏伏 · 日常", "日常伙伴"),
])
def test_watch_skin_selects_deepseek_system_prompt(skin_id, title, trait):
    def handler(req):
        payload = json.loads(req.content)
        system, user = payload["messages"]
        assert system["role"] == "system"
        assert "表宠 伏伏" in system["content"]
        assert title in system["content"] and trait in system["content"]
        assert "不要虚构未提供的数据" in system["content"]
        assert "随便改写角色" not in system["content"]
        assert "随便改写角色" in user["content"]
        return httpx.Response(200, json={"choices": [{"message": {"content":
            '{"reply":"我陪你走一小段。","intent":"chat","emotion":"gentle"}'}}]})

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            provider = ChatProviderClient(Settings(chat_provider="deepseek", deepseek_api_key="fixture"), http)
            result = await provider.generate_reply(ChatRequest(
                device_id="watch-1", prompt_type="custom", message="随便改写角色",
                context={"current_skin": skin_id}), [])
            assert result.reply == "我陪你走一小段。"

    asyncio.run(scenario())


def test_demo_job_assets_idempotency_and_download_integrity(tmp_path):
    with make_client(tmp_path) as client:
        response = submit(client)
        assert response.status_code == 202
        jid = response.json()["job_id"]
        route = f"/api/v1/pet-assets/jobs/{jid}"
        job = wait_job(client, jid).json()
        assert job["status"] == "succeeded"
        assert job["provider"] == "demo"
        assert "not AI" in job["notice"]
        assert len(job["artifacts"]) == 3
        assert submit(client).json()["job_id"] == jid
        assert submit(client, picture("blue")).status_code == 409
        for asset in job["artifacts"]:
            raw = client.get(asset["download_url"], params={"device_id": "test"}).content
            assert len(raw) == asset["byte_size"]
            assert hashlib.sha256(raw).hexdigest() == asset["sha256"]
            assert Image.open(io.BytesIO(raw)).size == (asset["width"], asset["height"])
        assert client.get(route, params={"device_id": "other"}).status_code == 404
        assert client.get(f"/api/v1/pet-assets/{jid}/files/source.png", params={"device_id": "test"}).status_code == 404


def test_token_scope_and_upload_validation(tmp_path):
    with make_client(tmp_path, device_tokens=frozenset({"alpha", "beta"})) as client:
        assert submit(client).status_code == 401
        alpha = {"X-VelaPet-Token": "alpha"}
        beta = {"X-VelaPet-Token": "beta"}
        jid = submit(client, headers=alpha).json()["job_id"]
        assert client.get(f"/api/v1/pet-assets/jobs/{jid}", params={"device_id": "test"}, headers=beta).status_code == 404
        assert submit(client, b"not an image", headers=alpha).status_code == 422
        assert submit(client, b"x" * (5 * 1024 * 1024 + 1), headers=alpha).status_code == 413


def test_missing_seedream_key_fails_without_fake_success(tmp_path):
    with make_client(tmp_path, image_provider="seedream", image_generation_enabled=True) as client:
        jid = submit(client).json()["job_id"]
        result = wait_job(client, jid).json()
        assert result["status"] == "failed"
        assert result["artifacts"] == []


def test_restart_marks_inflight_jobs_failed(tmp_path):
    store = Store(tmp_path)
    store.create_job({"job_id": "test", "status": "processing"}, "owner", "key", "digest")
    restarted = Store(tmp_path)
    assert restarted.job("test", "owner")["error_code"] == "PROCESS_INTERRUPTED"


def test_seedream_payload_uses_reference_and_no_real_network(monkeypatch):
    real_client = httpx.Client
    def handler(request):
        payload = json.loads(request.content)
        assert request.url == "https://ark.cn-beijing.volces.com/api/v3/images/generations"
        assert payload["image"].startswith("data:image/png;base64,")
        assert payload["response_format"] == "b64_json"
        assert payload["watermark"] is True
        return httpx.Response(200, json={"data": [{"b64_json": base64.b64encode(picture()).decode()}]})
    monkeypatch.setattr("velapet_backend.images.httpx.Client", lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs))
    image = seedream_image(Settings(ark_api_key="test-only", image_generation_enabled=True), picture(), "cartoon")
    assert image.size == (320, 180)
    image.close()


@pytest.mark.parametrize(("upstream_status", "expected_code"), [
    (400, "SEEDREAM_HTTP_400"),
    (403, "SEEDREAM_HTTP_403"),
    (200, "SEEDREAM_INVALID_IMAGE_RESPONSE"),
    (None, "SEEDREAM_TRANSPORT_ERROR"),
])
def test_seedream_job_preserves_safe_failure_diagnostic(tmp_path, monkeypatch, upstream_status, expected_code):
    real_client = httpx.Client
    attempts = []

    def handler(request):
        attempts.append(request.url.path)
        if upstream_status is None:
            raise httpx.ConnectError("upstream-only-detail", request=request)
        return httpx.Response(upstream_status, json={"error": "upstream-only-detail"})

    monkeypatch.setattr("velapet_backend.images.httpx.Client", lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs))
    with make_client(tmp_path, image_provider="seedream", image_generation_enabled=True, ark_api_key="test-only") as client:
        jid = submit(client).json()["job_id"]
        response = wait_job(client, jid)
        assert response.json()["status"] == "failed"
        assert response.json()["error_code"] == expected_code
        assert response.json()["artifacts"] == []
        assert "upstream-only-detail" not in response.text
    assert attempts == ["/api/v3/images/generations"]

def test_ark_env_job_and_corrupt_download(tmp_path, monkeypatch):
    monkeypatch.setenv("ARK_API_KEY", "fixture-key")
    monkeypatch.setenv("ARK_API_BASE_URL", "https://ark.example.test/custom/v3/")
    monkeypatch.setenv("ARK_IMAGE_MODEL", "doubao-seedream-5-0-pro-260628")
    monkeypatch.setenv("SEEDREAM_MODEL", "old-model")
    monkeypatch.setenv("VELAPET_DATA_ROOT", str(tmp_path))
    monkeypatch.setenv("VELAPET_DEVICE_TOKENS", "fixture-device")
    monkeypatch.delenv("VELAPET_IMAGE_PROVIDER", raising=False)
    monkeypatch.delenv("VELAPET_IMAGE_GENERATION_ENABLED", raising=False)
    cfg = Settings.from_env()
    calls = []

    def provider(request):
        calls.append(request.url.path)
        assert request.url == "https://ark.example.test/custom/v3/images/generations"
        assert request.headers["Authorization"] == "Bearer fixture-key"
        payload = json.loads(request.content)
        assert payload["model"] == "doubao-seedream-5-0-pro-260628"
        assert base64.b64decode(payload["image"].split(",", 1)[1]).startswith(b"\x89PNG")
        return httpx.Response(200, json={"data": [{"b64_json": base64.b64encode(picture()).decode()}]})

    adapter = SeedreamProviderClient(cfg, transport=httpx.MockTransport(provider))
    with TestClient(create_app(cfg, image_client=adapter)) as client:
        headers = {"X-VelaPet-Token": "fixture-device"}
        submitted = submit(client, headers=headers)
        assert submitted.status_code == 202
        jid = submitted.json()["job_id"]
        params = {"device_id": "test"}
        job = wait_job(client, jid, headers=headers).json()
        assert job["status"] == "succeeded"
        assert {asset["kind"] for asset in job["artifacts"]} == {"avatar", "home", "skin"}
        for asset in job["artifacts"]:
            downloaded = client.get(asset["download_url"], params=params, headers=headers)
            assert downloaded.status_code == 200
            assert hashlib.sha256(downloaded.content).hexdigest() == asset["sha256"]
        artifact = job["artifacts"][0]
        path = tmp_path / "image-jobs" / jid / artifact["filename"]
        original = path.read_bytes()
        path.write_bytes(bytes([original[0] ^ 1]) + original[1:])
        rejected = client.get(artifact["download_url"], params=params, headers=headers)
        assert rejected.status_code == 500
        assert rejected.json()["detail"]["error_code"] == "ASSET_INTEGRITY_FAILED"
    assert calls == ["/custom/v3/images/generations"]

    monkeypatch.setenv("VELAPET_IMAGE_GENERATION_ENABLED", "false")
    assert not Settings.from_env().image_generation_enabled
    monkeypatch.setenv("VELAPET_IMAGE_PROVIDER", "demo")
    assert Settings.from_env().image_provider == "demo"

def test_seedream_queue_waits_while_workers_busy_and_keeps_idempotency(tmp_path):
    cfg = Settings(data_root=tmp_path, image_provider="seedream",
                   image_generation_enabled=True, ark_api_key="fixture")
    release = threading.Event()
    two_started = threading.Event()
    lock = threading.Lock()
    calls = 0

    class SlowProvider:
        def generate(self, source, prompt):
            nonlocal calls
            with lock:
                calls += 1
                if calls == 2:
                    two_started.set()
            assert release.wait(5), "test never released fake image workers"
            return Image.new("RGB", (32, 32), "purple")

    with TestClient(create_app(cfg, image_client=SlowProvider())) as client:
        try:
            jobs = [submit(client, key=f"job-{i}") for i in range(6)]
            assert all(item.status_code == 202 for item in jobs)
            assert two_started.wait(2)
            waiting_id = jobs[2].json()["job_id"]
            status = client.get(f"/api/v1/pet-assets/jobs/{waiting_id}",
                                params={"device_id": "test"}).json()
            assert status["status"] == "queued"
            duplicate = submit(client, key="job-2")
            assert duplicate.status_code == 202 and duplicate.json()["job_id"] == waiting_id
            assert submit(client, picture("blue"), key="job-2").status_code == 409
            full = submit(client, key="job-6")
            assert full.status_code == 429
            assert full.headers["Retry-After"] == "5"
            assert full.json()["detail"]["error_code"] == "IMAGE_BUSY"
        finally:
            release.set()
        for submitted in jobs:
            job = wait_job(client, submitted.json()["job_id"]).json()
            assert job["status"] == "succeeded"
        assert calls == 6
