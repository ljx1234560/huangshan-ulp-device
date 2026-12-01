"""Download one approved official Fufu source image without exposing credentials in argv."""

from __future__ import annotations

import argparse
import getpass
import os
from pathlib import Path

import httpx


def main() -> int:
    parser = argparse.ArgumentParser(description="Download an approved VelaPet firmware candidate source image")
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--asset-id", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    email = os.getenv("VELAPET_HANDOFF_EMAIL", "").strip()
    if not email:
        raise SystemExit("请先设置 VELAPET_HANDOFF_EMAIL（仅邮箱，不是 API Key）")
    password = getpass.getpass("VelaPet 管理员密码: ")
    with httpx.Client(base_url=args.base_url.rstrip("/"), timeout=30, follow_redirects=False) as client:
        login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
        login.raise_for_status()
        response = client.get(f"/api/v1/admin/pet-assets/{args.asset_id}/firmware-source")
        response.raise_for_status()
        if not response.headers.get("content-type", "").startswith("image/"):
            raise SystemExit("服务端未返回图片内容，已拒绝保存")
        skin_id = response.headers.get("x-velapet-firmware-skin-id", "")
        if not skin_id.startswith("ai_"):
            raise SystemExit("服务端未返回有效固件皮肤 ID，已拒绝保存")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(response.content)
    print(f"已保存审核通过的源图：{args.output}（skin_id={skin_id}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
