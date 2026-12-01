"""Provision the device-only HTTPS header for an AI firmware build."""
import argparse
import getpass
import json
import os
from pathlib import Path
import re


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True, help="backend TLS hostname, without URL scheme")
    parser.add_argument("--port", type=int, default=443)
    parser.add_argument("--device-id", required=True)
    parser.add_argument("--ca", type=Path, required=True, help="trusted CA certificate in PEM format")
    args = parser.parse_args()
    token = os.environ.get("VELAPET_WATCH_DEVICE_TOKEN") or getpass.getpass("Watch device token: ")
    if not re.fullmatch(r"[A-Za-z0-9.-]{1,127}", args.host) or not 1 <= args.port <= 65535:
        parser.error("invalid backend hostname or port")
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", args.device_id):
        parser.error("invalid device ID")
    if not re.fullmatch(r"[\x21-\x7e]{1,128}", token):
        parser.error("device token must contain 1–128 visible ASCII characters")
    if token.lower().startswith(("sk-", "ark-", "mimo-")):
        parser.error("use the device-access token, never a model API key")
    ca = args.ca.read_text(encoding="ascii")
    blocks = re.findall(r"-----BEGIN CERTIFICATE-----\s+[A-Za-z0-9+/=\s]+?-----END CERTIFICATE-----", ca)
    if not blocks or len(ca) > 16 * 1024 or ca.count("-----BEGIN") != len(blocks):
        parser.error("provide only PEM certificates")
    path = Path(__file__).resolve().parents[1] / "src" / "services" / "vp_chat_http_local.h"
    values = {"HOST": args.host, "PORT": str(args.port), "DEVICE_ID": args.device_id,
              "TOKEN": token, "CA_PEM": "\n".join(blocks) + "\n"}
    lines = [f"#define VP_CHAT_HTTP_{name} {json.dumps(value)}" for name, value in values.items()]
    path.write_text("\n".join(lines) + "\n", encoding="ascii")
    print("Wrote the ignored watch provisioning header.")


if __name__ == "__main__":
    main()
