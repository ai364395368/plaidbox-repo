#!/usr/bin/env python3
"""PlaidBox 第三方源一键构建与签名脚本（tesla-appstore-index/v2）。

用法：
  python3 build_repo.py --base-url https://<username>.github.io/<repo>
"""
import argparse
import hashlib
import json
import os
import subprocess
import tarfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PKGS_DIR = ROOT / "pkgs"
ICONS_DIR = ROOT / "icons"
KEY_FILE = ROOT / "repo.key"
PUB_FILE = ROOT / "repo.pub"
INDEX_FILE = ROOT / "index.json"
SIG_FILE = ROOT / "index.json.sig"


def ensure_keypair():
    if not KEY_FILE.exists():
        subprocess.run(
            ["openssl", "ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", str(KEY_FILE)],
            check=True,
        )
        os.chmod(KEY_FILE, 0o600)
    if not PUB_FILE.exists():
        subprocess.run(
            ["openssl", "ec", "-in", str(KEY_FILE), "-pubout", "-out", str(PUB_FILE)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    pub_pem = PUB_FILE.read_text(encoding="utf-8")
    pub_sha = hashlib.sha256(pub_pem.encode("utf-8")).hexdigest()
    return pub_pem, pub_sha


def read_package(tpkg_path: Path, base_url: str):
    raw = tpkg_path.read_bytes()
    sha256 = hashlib.sha256(raw).hexdigest()
    size_bytes = len(raw)

    with tarfile.open(tpkg_path, "r:gz") as tf:
        names = tf.getnames()
        tpkg_member = next((n for n in names if n.endswith("/tpkg.json") or n == "tpkg.json"), None)
        if not tpkg_member:
            raise ValueError(f"{tpkg_path.name} 缺少 tpkg.json")
        meta = json.loads(tf.extractfile(tpkg_member).read().decode("utf-8"))

        app_id = meta["app_id"]
        icon_url = ""
        icon_member = next(
            (n for n in names if n.endswith("/store_icon.png") or n.endswith("/icon.png")),
            None,
        )
        if icon_member:
            ICONS_DIR.mkdir(parents=True, exist_ok=True)
            icon_out = ICONS_DIR / f"{app_id}.png"
            icon_out.write_bytes(tf.extractfile(icon_member).read())
            icon_url = f"{base_url}/icons/{app_id}.png"

    return {
        "app_id": app_id,
        "name": meta.get("name", app_id),
        "launcher_title_ascii": meta.get("launcher_title_ascii", app_id),
        "summary": meta.get("summary", ""),
        "category": meta.get("category", "tools"),
        "type": meta.get("type", "webapp"),
        "surfaces": meta.get("surfaces", ["dock"]),
        "switch_meta": meta.get("switch_meta", {}),
        "version": meta.get("version", "1.0.0"),
        "glyph": meta.get("glyph", ""),
        "color": meta.get("color", ""),
        "icon_url": icon_url,
        "package_url": f"{base_url}/pkgs/{tpkg_path.name}",
        "sha256": sha256,
        "size_bytes": size_bytes,
        "min_os_arch": meta.get("min_os_arch", "x86_64"),
        "max_glibc": meta.get("max_glibc", "2.34"),
        "min_store_version": meta.get("min_store_version", ""),
        "permission_level": meta.get("permission_level", "L1"),
        "permissions": meta.get("permissions", []),
        "runtime": meta.get("runtime", {}),
        "compatibility": meta.get("compatibility", {}),
        "changelog": meta.get("changelog", ""),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True, help="例如 https://username.github.io/plaidbox-repo")
    ap.add_argument("--id", default="my-private-repo", help="源 ID")
    ap.add_argument("--name", default="我的自建源", help="源显示名称")
    ap.add_argument("--maintainer", default="owner", help="维护者名称")
    args = ap.parse_args()

    base_url = args.base_url.rstrip("/")
    pub_pem, pub_sha = ensure_keypair()

    PKGS_DIR.mkdir(parents=True, exist_ok=True)
    ICONS_DIR.mkdir(parents=True, exist_ok=True)

    packages = []
    for tpkg in sorted(PKGS_DIR.glob("*.tpkg.tar.gz")):
        pkg = read_package(tpkg, base_url)
        packages.append(pkg)
        print(f"[+] {pkg['app_id']} v{pkg['version']} ({pkg['size_bytes']} B, sha256={pkg['sha256'][:12]}...)")

    index = {
        "schema": "tesla-appstore-index/v2",
        "repo": {
            "id": args.id,
            "name": args.name,
            "maintainer": args.maintainer,
            "homepage": base_url,
            "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "pubkey_ecdsa_p256_pem": pub_pem,
            "pubkey_sha256": pub_sha,
        },
        "packages": packages,
    }
    INDEX_FILE.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 生成 ECDSA P-256 签名并按 PlaidBox 官方格式做 Base64 编码（单行文本）
    import base64
    raw_sig = subprocess.run(
        ["openssl", "dgst", "-sha256", "-sign", str(KEY_FILE), str(INDEX_FILE)],
        check=True,
        capture_output=True,
    ).stdout
    SIG_FILE.write_text(base64.b64encode(raw_sig).decode("ascii") + "\n", encoding="ascii")
    # 解码回 DER 做自校验
    tmp_der = ROOT / ".tmp_verify.sig"
    tmp_der.write_bytes(base64.b64decode(SIG_FILE.read_text(encoding="ascii").strip()))
    try:
        subprocess.run(
            ["openssl", "dgst", "-sha256", "-verify", str(PUB_FILE), "-signature", str(tmp_der), str(INDEX_FILE)],
            check=True,
        )
    finally:
        tmp_der.unlink(missing_ok=True)
    print(f"[✓] 已生成 {INDEX_FILE.name} 与 {SIG_FILE.name}（共 {len(packages)} 个应用）")
    print(f"[✓] 车机添加源地址: {base_url}/index.json")


if __name__ == "__main__":
    main()
