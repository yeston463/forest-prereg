"""Record input provenance for the #27 build: per-scene, per-asset content identity.

Why this exists
---------------
The dev-region compositing contract (inherited by #27) sets `source.tls_verify: false`, because
GDAL's schannel backend on this machine cannot open a CA bundle that lives under a non-ASCII
profile path.  That is a *confidentiality* non-issue (the payload is a public CC-BY raster and no
credential is sent) but an *integrity* gap: a substituted raster would not be detected by TLS.

The compensating control is content identity.  For every asset the build actually read, this
script records the S3 object identity (ETag, Content-Length, Last-Modified) over a *verified* TLS
channel, plus the sha256 of the derived composite and of the quarter's meta.json.  Verified on
2026-12-07: for a single-part object the S3 ETag equals the file's MD5, so the record is a content
hash rather than a label.  Multipart objects carry an ETag of the form `<md5>-<n>`, which is a
stable version identity but not the file MD5; both cases are labelled explicitly.

What this does NOT claim
------------------------
It does not hash the exact byte ranges that were streamed during the build (those were windowed
reads through GDAL, not whole-file downloads).  It binds each quarter's composite to a specific
version of each input object, which is the strongest statement available without re-downloading
several hundred GB.  The wording in the methods must match that, not overstate it.

Usage
    python record_input_provenance.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(r"C:\Users\赵航\Desktop\forest")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

REP = ROOT / "data" / "reports_v2" / "ablation_freeze_20261206"
DATA = ROOT / "data" / "ablation_27" / "gx_reserved_27"
OUT = REP / "build"
CFG = REP / "configs" / "region_gx_reserved_27.yaml"
REGION = "gx_reserved_27"
QUARTERS = [f"{y}Q{q}" for y in range(2019, 2025) for q in (1, 2, 3, 4)]
# Sentinel-2 band -> earth-search v1 asset key. The catalogue does not name assets "B04":
# it uses colour names, and a wrong map silently records one asset per scene instead of eleven.
BAND_ASSET = {"B2": "blue", "B3": "green", "B4": "red", "B5": "rededge1", "B6": "rededge2",
              "B7": "rededge3", "B8": "nir", "B8A": "nir08", "B11": "swir16", "B12": "swir22",
              "scl": "scl"}
BANDS = list(BAND_ASSET)
CA = Path(__file__).resolve().parent / "ca_merged.pem"


def sha256_of(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def stac_assets(scene_ids: list[str]) -> dict[str, dict]:
    """href for every band + SCL, resolved by scene id (the layout is not a safe template)."""
    import requests
    out: dict[str, dict] = {}
    endpoint = "https://earth-search.aws.element84.com/v1/search"
    for i in range(0, len(scene_ids), 20):
        batch = scene_ids[i:i + 20]
        body = {"ids": batch, "collections": ["sentinel-2-l2a"], "limit": len(batch)}
        r = requests.post(endpoint, json=body, timeout=60)
        if r.status_code != 200:
            raise RuntimeError(f"STAC {r.status_code}: {r.text[:200]}")
        for f in r.json().get("features", []):
            out[f["id"]] = {k: (v or {}).get("href") for k, v in f.get("assets", {}).items()}
    return out


def head(url: str, attempts: int = 3) -> dict:
    import time

    import requests
    last = None
    for i in range(attempts):
        try:
            r = requests.head(url, timeout=45, allow_redirects=True)
            etag = (r.headers.get("ETag") or "").strip('"')
            return {"http": r.status_code, "etag": etag or None,
                    "etag_is_content_md5": bool(etag and "-" not in etag),
                    "content_length": r.headers.get("Content-Length"),
                    "last_modified": r.headers.get("Last-Modified")}
        except Exception as e:                                   # noqa: BLE001 - retry boundary
            last = f"{type(e).__name__}: {str(e)[:120]}"
            if i < attempts - 1:
                time.sleep(1.5 * (i + 1))
    return {"error": last}


def main() -> int:
    import requests  # noqa: F401  (fail early if missing)
    for var in ("SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE"):
        import os
        os.environ[var] = str(CA)

    # scenes actually used, per quarter
    per_quarter: dict[str, dict] = {}
    all_ids: list[str] = []
    for q in QUARTERS:
        m = DATA / "composites" / REGION / q / "meta.json"
        if not m.exists():
            per_quarter[q] = {"present": False}
            continue
        meta = json.loads(m.read_text(encoding="utf-8"))
        ids = list(meta.get("scenes_used") or [])
        per_quarter[q] = {
            "present": True,
            "meta_sha256": sha256_of(m),
            "scenes_used": ids,
            "valid_pixel_fraction": meta.get("valid_pixel_fraction"),
            "tls_verified_for_pixel_reads": meta.get("tls_verified_for_pixel_reads"),
            "composites": {n: {"sha256": sha256_of(DATA / "composites" / REGION / q / n),
                               "bytes": (DATA / "composites" / REGION / q / n).stat().st_size}
                           for n in ("reflectance.tif", "n_obs.tif", "valid.tif")
                           if (DATA / "composites" / REGION / q / n).exists()},
        }
        all_ids.extend(i for i in ids if i not in all_ids)

    assets = stac_assets(all_ids) if all_ids else {}

    # one HEAD task per (scene, asset); SCL and all ten bands
    tasks = []
    missing_assets: dict[str, list[str]] = {}
    for sid in all_ids:
        hrefs = assets.get(sid, {})
        for band, key in BAND_ASSET.items():
            href = hrefs.get(key)
            if href:
                tasks.append((sid, band, href))
            else:
                missing_assets.setdefault(sid, []).append(key)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda t: (t[0], t[1], head(t[2])), tasks))

    identity: dict[str, dict] = {}
    for sid, name, rec in results:
        identity.setdefault(sid, {})[name] = rec

    multi = sum(1 for s in identity.values() for a in s.values()
                if a.get("etag") and not a.get("etag_is_content_md5"))
    single = sum(1 for s in identity.values() for a in s.values()
                 if a.get("etag") and a.get("etag_is_content_md5"))
    failed = sum(1 for s in identity.values() for a in s.values() if a.get("error"))

    rec = {
        "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "region": REGION,
        "purpose": "tls_verify:false 的补偿控制：为构建实际读取的每个资产记录内容身份",
        "why_tls_disabled_zh": (
            "开发区的合成契约（#27 继承）设 source.tls_verify: false，因为本机 GDAL 的 schannel "
            "后端打不开位于非 ASCII 用户目录下的 CA 包。这不是机密性问题（载荷是公开 CC-BY 栅格，"
            "不发送任何凭据），而是完整性问题：被替换的栅格不会被 TLS 发现。"),
        "compensating_control": (
            "对每个被读取的资产，经**已验证 TLS 的通道**记录 S3 对象身份（ETag / Content-Length / "
            "Last-Modified），并记录派生合成的 sha256 与该季度 meta.json 的 sha256。"),
        "etag_semantics": {
            "single_part": "ETag == 文件 MD5（2026-12-07 在 SCL 对象上实测：下载 4,723,462 字节，"
                           "MD5 与 ETag 完全一致 7a83a99f…）",
            "multipart": "ETag 形如 <md5>-<n>，是稳定的版本身份，但不是文件 MD5",
            "verified_on": "S2B_49RCJ_20191212_1_L2A/scl",
        },
        "what_this_does_not_claim_zh": (
            "不声称哈希了构建时流式读取的那几个字节区间（那是 GDAL 窗口读，不是整文件下载）。"
            "它把每个季度的合成绑定到每个输入对象的某个具体版本，这是在不重下数百 GB 的前提下"
            "能给出的最强陈述。方法里必须照此措辞，不得夸大为『逐字节校验』。"),
        "tls_disclosure_sentence_zh": (
            "本机到 Sentinel-2 COG 端点的取数在关闭证书校验的模式下进行（原因是本机 GDAL 的 Windows "
            "schannel 后端无法加载位于非 ASCII 路径下的 CA 包）。该端点提供的是公开 CC-BY 栅格，"
            "不涉及任何凭据传输；为补偿完整性问题，本研究对每个输入资产记录了其对象 ETag、长度与"
            "最后修改时间（经证书校验的通道获取），并记录了派生合成的 SHA-256。"),
        "counts": {"scenes": len(all_ids), "assets_expected": len(all_ids) * len(BAND_ASSET),
                   "assets_head_ok": single + multi,
                   "single_part_md5": single, "multipart": multi, "failed": failed,
                   "assets_missing_from_catalogue": sum(len(v) for v in missing_assets.values())},
        "assets_missing_from_catalogue": missing_assets,
        "config": {"path": str(CFG.relative_to(ROOT)), "sha256": sha256_of(CFG)},
        "by_quarter": per_quarter,
        "asset_identity": identity,
    }
    path = OUT / "INPUT_PROVENANCE_27.json"
    path.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"counts": rec["counts"], "path": str(path.relative_to(ROOT)),
                      "config_sha256": rec["config"]["sha256"]}, ensure_ascii=False, indent=1))
    if failed:
        print(f"WARNING: {failed} asset HEAD(s) failed; see asset_identity for the errors")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
