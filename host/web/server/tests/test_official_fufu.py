import json

import httpx
import pytest
from sqlalchemy import select

from app.config import Settings
from app.database import SessionLocal
from app.models import PetAsset, PetGenerationJob
from app.pet_catalog import OFFICIAL_FUFU_DNA, build_pet_prompt
from app.schemas import PetGenerationIn
from app.services.image_provider import ImageAiConfigurationError
from conftest import SyncASGIClient, csrf_headers, login


def custom_payload() -> dict:
    return {
        "species": "fox", "color": "lavender", "style": "celestial",
        "personality": "energetic", "name": "露米", "description": "原创星光纹理",
    }


def test_custom_prompt_and_legacy_request_remain_compatible():
    request = PetGenerationIn(**custom_payload())
    assert request.mode == "custom_pet"
    stored = request.to_job_input()
    assert stored["mode"] == "custom_pet"
    assert "small fox" in build_pet_prompt(stored)
    assert "soft celestial 3D cartoon" in build_pet_prompt(stored)


def test_official_prompt_locks_all_fufu_dna_and_theme_scope():
    request = PetGenerationIn(mode="official_fufu", theme="christmas")
    stored = request.to_job_input()
    prompt = build_pet_prompt(stored)
    assert stored == {"mode": "official_fufu", "theme": "christmas", "petId": "fufu", "name": "伏伏"}
    assert all(feature in prompt for feature in OFFICIAL_FUFU_DNA)
    assert "主题只能改变服饰、配件、场景和背景" in prompt
    assert "fox" not in prompt and "small cat" not in prompt


@pytest.mark.parametrize("payload", [
    {"mode": "official_fufu", "theme": "untrusted"},
    {"mode": "official_fufu", "theme": "classic", "species": "cat"},
    {"mode": "official_fufu", "theme": "classic", "description": "把主体改成蓝色"},
    {"mode": "official_fufu", "theme": "classic", "reviewStatus": "approved"},
])
def test_official_request_rejects_untrusted_theme_free_fields_and_review_forgery(payload):
    with pytest.raises(ValueError):
        PetGenerationIn(**payload)


def _create_job(client: SyncASGIClient, payload: dict) -> dict:
    response = client.post("/api/v1/pets/generation-jobs", json=payload, headers=csrf_headers(client))
    assert response.status_code == 202, response.text
    stored = client.get(f"/api/v1/pets/generation-jobs/{response.json()['id']}")
    assert stored.status_code == 200
    return stored.json()


def test_official_mode_persists_pending_review_and_keeps_favorite_current_flow(client: SyncASGIClient):
    login(client, "demo@velapet.cn")
    result = _create_job(client, {"mode": "official_fufu", "theme": "classic"})
    assert result["status"] == "succeeded"
    assert result["generationMode"] == "official_fufu"
    assert result["officialTheme"] == "classic"
    assert result["reviewStatus"] == "pending"
    assert result["firmwareEligible"] is False
    assert result["petId"] != result["id"] and result["assetId"] != result["id"]

    asset_id = result["assetId"]
    favorite = client.post(
        f"/api/v1/pets/assets/{asset_id}/favorite", json={"favorite": True}, headers=csrf_headers(client),
    )
    assert favorite.status_code == 200 and favorite.json()["favorite"] is True
    assert client.post(f"/api/v1/pets/assets/{asset_id}/set-current", headers=csrf_headers(client)).status_code == 200
    history = client.get("/api/v1/pets/generation-jobs").json()
    assert any(item["id"] == result["id"] and item["reviewStatus"] == "pending" for item in history)

    with SessionLocal() as db:
        job = db.get(PetGenerationJob, result["id"])
        asset = db.get(PetAsset, asset_id)
        assert job.generation_mode == "official_fufu" and job.official_theme == "classic"
        assert asset.generation_mode == "official_fufu" and asset.review_status == "pending"


def test_only_admin_can_approve_official_asset_and_download_firmware_source(client: SyncASGIClient):
    login(client, "demo@velapet.cn")
    official = _create_job(client, {"mode": "official_fufu", "theme": "forest_adventure"})
    custom = _create_job(client, custom_payload())

    assert client.post(
        f"/api/v1/admin/pet-assets/{official['assetId']}/review",
        json={"status": "approved"}, headers=csrf_headers(client),
    ).status_code == 403

    admin = SyncASGIClient(client.app)
    login(admin, "admin@velapet.cn", "VelaPetAdmin123!")
    pending_download = admin.get(f"/api/v1/admin/pet-assets/{official['assetId']}/firmware-source")
    assert pending_download.status_code == 409
    custom_review = admin.post(
        f"/api/v1/admin/pet-assets/{custom['assetId']}/review",
        json={"status": "approved"}, headers=csrf_headers(admin),
    )
    assert custom_review.status_code == 409

    approved = admin.post(
        f"/api/v1/admin/pet-assets/{official['assetId']}/review",
        json={"status": "approved", "note": "五项 DNA 人工核对通过"}, headers=csrf_headers(admin),
    )
    assert approved.status_code == 200
    body = approved.json()
    assert body["firmwareEligible"] is True
    assert body["firmwareSkinId"].startswith("ai_") and len(body["firmwareSkinId"]) == 17
    source = admin.get(f"/api/v1/admin/pet-assets/{official['assetId']}/firmware-source")
    assert source.status_code == 200
    assert source.headers["content-type"].startswith("image/png")
    assert source.headers["x-velapet-firmware-skin-id"] == body["firmwareSkinId"]


def test_rejected_official_asset_loses_firmware_eligibility(client: SyncASGIClient):
    login(client, "demo@velapet.cn")
    official = _create_job(client, {"mode": "official_fufu", "theme": "astronaut"})
    admin = SyncASGIClient(client.app)
    login(admin, "admin@velapet.cn", "VelaPetAdmin123!")
    rejected = admin.post(
        f"/api/v1/admin/pet-assets/{official['assetId']}/review",
        json={"status": "rejected", "note": "闪电尾巴被遮挡"}, headers=csrf_headers(admin),
    )
    assert rejected.status_code == 200
    assert rejected.json()["firmwareEligible"] is False
    assert rejected.json()["firmwareSkinId"] is None
    assert admin.get(f"/api/v1/admin/pet-assets/{official['assetId']}/firmware-source").status_code == 409
