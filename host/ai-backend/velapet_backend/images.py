"""Reference-image jobs. Demo mode resizes the upload; it is NOT AI generation."""
import hashlib
import io
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from uuid import uuid4

import httpx
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import Response
from PIL import Image, ImageOps, UnidentifiedImageError
from starlette.concurrency import run_in_threadpool

from .config import Settings
from .image_provider import MAX_OUTPUT, SeedreamProviderClient, SeedreamResponseError, decode_image
from .store import owner_key

MAX_UPLOAD = 5 * 1024 * 1024
IMAGE_WORKERS = 2
MAX_WAITING_JOBS = 4
SIZES = {"avatar": (128, 128), "home": (240, 240), "skin": (160, 160)}
STYLES = {
    "cartoon": "Q版卡通表宠，保留参考宠物的毛色、耳形和标志特征，单一角色全身居中，浅色纯背景，无文字",
    "pixel": "像素游戏表宠，保留参考宠物特征，全身居中，清晰轮廓，浅色纯背景，无文字",
}


def seedream_image(cfg: Settings, source: bytes, style: str) -> Image.Image:
    return SeedreamProviderClient(cfg).generate(source, STYLES[style])


def image_router(cfg, store, auth, image_client=None):
    executor: ThreadPoolExecutor | None = None
    # Each accepted request reserves a slot until cleanup. Waiting jobs keep
    # only the bounded original upload, not a decoded image.
    slots = threading.BoundedSemaphore(IMAGE_WORKERS + MAX_WAITING_JOBS)

    @asynccontextmanager
    async def lifespan(_app):
        nonlocal executor
        pool = ThreadPoolExecutor(max_workers=IMAGE_WORKERS, thread_name_prefix="pet-image")
        executor = pool
        try:
            yield
        finally:
            executor = None
            await run_in_threadpool(pool.shutdown)

    router = APIRouter(dependencies=[Depends(auth)], lifespan=lifespan)
    root = cfg.data_root / "image-jobs"
    root.mkdir(exist_ok=True)

    @router.get("/api/v1/image-capabilities")
    def capabilities():
        return {"provider": cfg.image_provider,
                "generation_enabled": cfg.image_provider == "demo" or cfg.image_generation_enabled,
                "paid_generation": cfg.image_provider == "seedream",
                "styles": list(STYLES), "max_upload_bytes": MAX_UPLOAD,
                "max_processing_jobs": IMAGE_WORKERS, "max_waiting_jobs": MAX_WAITING_JOBS}

    def run_job(job, source_bytes):
        image = None
        try:
            job["status"] = "processing"
            store.update_job(job)
            image = decode_image(source_bytes)
            folder = root / job["job_id"]
            folder.mkdir()
            if cfg.image_provider == "seedream":
                source = io.BytesIO()
                image.save(source, format="PNG")
                generated = (image_client.generate(source.getvalue(), STYLES[job["style"]])
                             if image_client is not None else
                             seedream_image(cfg, source.getvalue(), job["style"]))
                image.close()
                image = generated
            artifacts = []
            for kind, dimensions in SIZES.items():
                output = ImageOps.pad(image, dimensions, color=(245, 245, 250))
                filename = kind + ".png"
                path = folder / filename
                with (folder / (filename + ".part")).open("wb") as stream:
                    output.save(stream, format="PNG")
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(folder / (filename + ".part"), path)
                raw = path.read_bytes()
                digest = hashlib.sha256(raw).hexdigest()
                artifacts.append({"kind": kind, "version": digest[:12], "sha256": digest,
                                  "byte_size": len(raw), "width": dimensions[0], "height": dimensions[1],
                                  "mime_type": "image/png", "filename": filename,
                                  "download_url": f"/api/v1/pet-assets/{job['job_id']}/files/{filename}"})
            job.update(status="succeeded", artifacts=artifacts)
        except Exception as exc:
            # Neither provider bodies nor credentials enter public errors.
            code = "IMAGE_GENERATION_FAILED"
            if isinstance(exc, ValueError) and str(exc) == "SEEDREAM_NOT_CONFIGURED":
                code = "SEEDREAM_NOT_CONFIGURED"
            elif isinstance(exc, httpx.TimeoutException):
                code = "PROVIDER_TIMEOUT_RESULT_UNKNOWN"
            elif isinstance(exc, httpx.HTTPStatusError):
                code = f"SEEDREAM_HTTP_{exc.response.status_code}"
            elif isinstance(exc, httpx.RequestError):
                code = "SEEDREAM_TRANSPORT_ERROR"
            elif isinstance(exc, SeedreamResponseError):
                code = "SEEDREAM_INVALID_IMAGE_RESPONSE"
            job.update(status="failed", error_code=code)
        finally:
            try:
                store.update_job(job)
            finally:
                if image is not None:
                    image.close()
                slots.release()

    async def validate_upload(raw):
        try:
            image = await run_in_threadpool(decode_image, raw)
            image.close()
        except (ValueError, UnidentifiedImageError, OSError, Image.DecompressionBombError,
                Image.DecompressionBombWarning) as exc:
            raise HTTPException(422, detail={"error_code": "IMAGE_INVALID"}) from exc

    @router.post("/api/v1/pet-assets/jobs", status_code=202)
    async def submit(file: UploadFile = File(...),
                     device_id: str = Form(..., pattern=r"^[A-Za-z0-9_.-]{1,64}$"),
                     style: str = Form("cartoon"),
                     idempotency_key: str = Form(..., min_length=1, max_length=64),
                     x_velapet_token: str | None = Header(None)):
        try:
            if cfg.image_provider == "seedream" and not cfg.image_generation_enabled:
                raise HTTPException(503, detail={"error_code": "IMAGE_GENERATION_DISABLED"})
            if style not in STYLES:
                raise HTTPException(422, detail={"error_code": "STYLE_UNSUPPORTED"})
            raw = await file.read(MAX_UPLOAD + 1)
        finally:
            await file.close()
        if len(raw) > MAX_UPLOAD:
            raise HTTPException(413, detail={"error_code": "UPLOAD_TOO_LARGE"})

        owner = owner_key(x_velapet_token, device_id)
        digest = hashlib.sha256(raw + style.encode()).hexdigest()
        try:
            existing = await run_in_threadpool(store.find_job, owner, idempotency_key, digest)
        except ValueError as exc:
            # Preserve upload validation before reporting a mismatched idempotency key.
            await validate_upload(raw)
            raise HTTPException(409, detail={"error_code": "IDEMPOTENCY_CONFLICT"}) from exc
        if existing is not None:
            return existing
        pool = executor
        if pool is None:
            raise HTTPException(503, detail={"error_code": "IMAGE_QUEUE_UNAVAILABLE"})
        if not slots.acquire(blocking=False):
            raise HTTPException(429, detail={"error_code": "IMAGE_BUSY"}, headers={"Retry-After": "5"})

        submitted = False
        try:
            await validate_upload(raw)
            new_job = {"job_id": uuid4().hex, "status": "queued", "style": style,
                       "provider": cfg.image_provider, "artifacts": [], "error_code": None,
                       "notice": "Demo: upload resized, not AI-generated" if cfg.image_provider == "demo" else "AI-generated image"}
            try:
                job, created = await run_in_threadpool(store.create_job, new_job, owner, idempotency_key, digest)
            except ValueError as exc:
                raise HTTPException(409, detail={"error_code": "IDEMPOTENCY_CONFLICT"}) from exc
            if created:
                pool.submit(run_job, job.copy(), raw)
                submitted = True
            return job
        finally:
            if not submitted:
                slots.release()

    def owned_job(jid, device_id, token):
        job = store.job(jid, owner_key(token, device_id))
        if job is None:
            raise HTTPException(404, detail={"error_code": "JOB_NOT_FOUND"})
        return job

    @router.get("/api/v1/pet-assets/jobs/{jid}")
    def status(jid: str, device_id: str, x_velapet_token: str | None = Header(None)):
        return owned_job(jid, device_id, x_velapet_token)

    @router.get("/api/v1/pet-assets/{jid}/files/{filename}")
    def download(jid: str, filename: str, device_id: str, x_velapet_token: str | None = Header(None)):
        job = owned_job(jid, device_id, x_velapet_token)
        asset = next((item for item in job["artifacts"] if item["filename"] == filename), None)
        if job["status"] != "succeeded" or asset is None:
            raise HTTPException(404)
        expected_size = asset["byte_size"]
        try:
            if not 0 < expected_size <= MAX_OUTPUT:
                raise OSError("invalid artifact manifest")
            with (root / job["job_id"] / filename).open("rb") as stream:
                raw = stream.read(expected_size + 1)
        except OSError:
            raise HTTPException(500, detail={"error_code": "ASSET_INTEGRITY_FAILED"}) from None
        if len(raw) != expected_size or hashlib.sha256(raw).hexdigest() != asset["sha256"]:
            raise HTTPException(500, detail={"error_code": "ASSET_INTEGRITY_FAILED"})
        return Response(raw, media_type="image/png")

    return router
