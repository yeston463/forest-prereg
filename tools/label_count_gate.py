"""#27 fallback label-count gate (v1.8).

Reads labels ONLY to count two positive totals on the frozen main-gate support:
  subblock_years : 80 m sub-block-year with loss_share >= 0.20
  cell_years     : 640 m cell-year with loss_share >= 0.02

No scores, no spatial distribution, no per-cell/per-subblock detail, no year breakdown.
The only stdout is a JSON object with those two counts and pass_boolean.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(r"C:\Users\赵航\Desktop\forest")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SCR = Path(__file__).resolve().parent
REP = ROOT / "data" / "reports_v2" / "ablation_freeze_20261206"
CFG = REP / "configs" / "region_gx_reserved_27.yaml"
MANIFEST = REP / "FREEZE_MANIFEST.jsonl"
BUILD = REP / "build"
MASK = BUILD / "support_mask.parquet"
TREE = ROOT / "data" / "ablation_27" / "gx_reserved_27" / "raw" / "hansen" / "gx_reserved_27_treecover.tif"
VALID_DIR = ROOT / "data" / "ablation_27" / "gx_reserved_27" / "composites" / "gx_reserved_27"
RECORD = BUILD / "LABEL_COUNT_RECORD.json"
CA_BUNDLE = SCR / "ca_merged.pem"

REGION = "gx_reserved_27"
YEARS = [2020, 2021, 2022, 2023, 2024]
CELL_PX = 64
SUB_PX = 8
CANOPY_LO, CANOPY_HI = 30, 255
MIN_REF_SHARE = 0.25
FLOOR = 150
SUB_THRESHOLD = 0.20
CELL_THRESHOLD = 0.02


def sha256_of(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_manifest() -> list[dict]:
    return [json.loads(x) for x in MANIFEST.read_text(encoding="utf-8").splitlines() if x.strip()]


def prepare_tls() -> dict:
    info = {"bundle": None, "certs": 0}
    try:
        import certifi
        system = Path(r"C:/Users/赵航/.workbuddy-ai/system-ca-bundle.pem")
        parts = []
        if system.exists():
            parts.append(system.read_text(encoding="utf-8", errors="ignore"))
        parts.append(Path(certifi.where()).read_text(encoding="utf-8", errors="ignore"))
        merged = "\n".join(p.rstrip() for p in parts) + "\n"
        CA_BUNDLE.write_text(merged, encoding="utf-8", newline="\n")
        info.update({"bundle": str(CA_BUNDLE.relative_to(ROOT)),
                     "certs": merged.count("BEGIN CERTIFICATE")})
    except Exception as exc:  # pragma: no cover
        info["error"] = f"{type(exc).__name__}: {exc}"
        return info
    for var in ("SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE",
                "GDAL_CURL_CA_BUNDLE", "PIP_CERT"):
        os.environ[var] = str(CA_BUNDLE)
    return info


def preflight() -> dict:
    recs = load_manifest()
    seals = [r for r in recs if r["status"] == "SEALED"]
    seal = max(seals, key=lambda r: r["seq"])
    lock = REP / seal.get("path", "ABLATION_CRITERIA_LOCKED.json")
    if seal["sha256"] != sha256_of(lock):
        raise SystemExit(f"REFUSED: governing seal mismatch at seq {seal['seq']}")
    if lock.name != "ABLATION_CRITERIA_LOCKED_v1.8.json":
        raise SystemExit(f"REFUSED: expected v1.8 governing protocol, got {lock.name}")

    mask_hash = sha256_of(MASK)
    if not any(r["artifact"] == "support_mask" and r["status"] == "RESOLVED"
               and r["sha256"] == mask_hash for r in recs):
        raise SystemExit("REFUSED: support_mask not RESOLVED with matching hash")

    bseal_path = BUILD / "BUILD_SEAL.json"
    bseal = json.loads(bseal_path.read_text(encoding="utf-8"))
    if bseal.get("labels_read") != "NONE" or bseal.get("scoring") != "NOT_PERFORMED":
        raise SystemExit("REFUSED: BUILD_SEAL no longer certifies pre-label state")

    if not any(r["artifact"] == "COUNT_SET" and r["status"] == "LOCKED_BEFORE_LABEL_READ"
               for r in recs):
        raise SystemExit("REFUSED: count_set not locked before label read")

    anchors = [r for r in recs if r["artifact"] == "EXTERNAL_ANCHOR"
               and r["status"] == "ZENODO_PUBLISHED_V18"]
    if not anchors:
        raise SystemExit("REFUSED: v1.8 Zenodo EXTERNAL_ANCHOR missing")

    stray = [str(p) for p in BUILD.rglob("*") if "lossyear" in p.name.lower()]
    if stray:
        raise SystemExit("REFUSED: a lossyear raster already exists in the build tree: " + stray[0])

    return {"governing_seal": seal["sha256"], "governing_seal_seq": seal["seq"],
            "support_mask_sha256": mask_hash,
            "zenodo_anchor_seq": anchors[-1]["seq"],
            "zenodo_doi": anchors[-1]["path"]}


def load_cfg() -> dict:
    from utils.config import load_config  # type: ignore
    return load_config(str(CFG))


def cell_counts(mask, rows: int, cols: int):
    import numpy as np
    return (mask[:rows * CELL_PX, :cols * CELL_PX]
            .reshape(rows, CELL_PX, cols, CELL_PX).sum(axis=(1, 3)))


def quarter_shares(canopy, rows: int, cols: int) -> dict[str, object]:
    import numpy as np
    import rasterio
    denom = np.maximum(cell_counts(canopy, rows, cols).astype(np.float64), 1.0)
    out = {}
    for q in [f"{y}Q{n}" for y in range(2019, 2025) for n in (3, 4)]:
        vp = VALID_DIR / q / "valid.tif"
        if not vp.exists():
            out[q] = np.zeros((rows, cols), dtype=np.float64)
            continue
        with rasterio.open(vp) as ds:
            valid = ds.read(1) > 0
        out[q] = cell_counts(canopy & valid, rows, cols).astype(np.float64) / denom
    return out


def mask_pass_by_quarter(mask_hash: str) -> dict[str, object]:
    import numpy as np
    import pandas as pd
    df = pd.read_parquet(MASK)
    rows = int(df["cell_row"].max()) + 1
    cols = int(df["cell_col"].max()) + 1
    out = {}
    for q, g in df.groupby("quarter"):
        arr = np.zeros((rows, cols), dtype=bool)
        arr[g["cell_row"].to_numpy(), g["cell_col"].to_numpy()] = (
            g["pass_mask"].to_numpy() & g["composite_present"].to_numpy()
        )
        out[str(q)] = arr
    return out, rows, cols


def usable_cell_years(canopy, rows: int, cols: int, shares: dict, passmap: dict):
    import numpy as np
    share_usable, full_usable = {}, {}
    for y in YEARS:
        tq, q4, q3 = f"{y}Q4", f"{y-1}Q4", f"{y-1}Q3"
        target_share_ok = shares[tq] >= MIN_REF_SHARE
        ref = np.zeros((rows, cols), dtype=bool)
        ref |= (shares[q4] >= MIN_REF_SHARE)
        ref_q3 = (shares[q3] >= MIN_REF_SHARE) & ~ref
        ref |= ref_q3
        share_ok = target_share_ok & ref
        full = share_ok & passmap[tq] & (passmap[q4] | ref_q3)
        share_usable[y], full_usable[y] = share_ok, full
    return share_usable, full_usable


def count_labels(loss, canopy, usable_by_year: dict[int, object]):
    """Return only the two positive totals. No per-cell state is retained."""
    import numpy as np
    subblock_years = 0
    cell_years = 0
    rows, cols = canopy.shape[0] // CELL_PX, canopy.shape[1] // CELL_PX
    for year, usable in usable_by_year.items():
        code = year - 2000
        loss_now = (loss == code) & canopy
        for r in np.nonzero(usable.any(axis=1))[0]:
            for c in np.nonzero(usable[r])[0]:
                if not usable[r, c]:
                    continue
                y0, x0 = r * CELL_PX, c * CELL_PX
                cell_canopy = int(canopy[y0:y0 + CELL_PX, x0:x0 + CELL_PX].sum())
                if cell_canopy <= 0:
                    continue
                cell_loss = int(loss_now[y0:y0 + CELL_PX, x0:x0 + CELL_PX].sum())
                if cell_loss / cell_canopy >= CELL_THRESHOLD:
                    cell_years += 1
                for sr in range(CELL_PX // SUB_PX):
                    sy = y0 + sr * SUB_PX
                    for sc in range(CELL_PX // SUB_PX):
                        sx = x0 + sc * SUB_PX
                        sub_canopy = int(canopy[sy:sy + SUB_PX, sx:sx + SUB_PX].sum())
                        if sub_canopy <= 0:
                            continue
                        sub_loss = int(loss_now[sy:sy + SUB_PX, sx:sx + SUB_PX].sum())
                        if sub_loss / sub_canopy >= SUB_THRESHOLD:
                            subblock_years += 1
    return int(subblock_years), int(cell_years)


def self_test() -> int:
    import numpy as np
    tree = np.full((64, 64), 100, dtype=np.uint16)
    canopy = (tree > CANOPY_LO) & (tree < CANOPY_HI)
    loss = np.zeros((64, 64), dtype=np.uint8)
    for i in range(11):
        sy, sx = (i // 4) * 8, (i % 4) * 8
        loss[sy:sy + 8, sx:sx + 8].flat[:13] = 20
    usable = {2020: np.ones((1, 1), dtype=bool)}
    s, c = count_labels(loss, canopy, usable)
    if (s, c) != (11, 1):
        raise SystemExit(f"SELFTEST FAIL expected (11,1) got ({s},{c})")
    print("SELFTEST OK subblock_years=11 cell_years=1")
    return 0


def run() -> int:
    import numpy as np
    import rasterio
    import pandas as pd
    from utils.geo import build_grid
    from utils.public_rasters import hansen_on_grid, hansen_url

    pre = preflight()
    prepare_tls()
    cfg = load_cfg()
    aoi = cfg["pilot_aoi"]
    grid = build_grid(float(aoi["center_lon"]), float(aoi["center_lat"]), float(aoi["size_m"]),
                      crs_epsg=aoi.get("crs_epsg") or None,
                      resolution_m=float(cfg["bands"]["analysis_resolution_m"]))
    verify_tls = bool(cfg["source"].get("tls_verify", True))

    with rasterio.open(TREE) as ds:
        tree = ds.read(1)
    layers = hansen_on_grid(grid, layers=("lossyear",), verify_tls=verify_tls)
    loss = layers["lossyear"].astype(np.int16)
    if loss.shape != tree.shape:
        raise SystemExit(f"REFUSED: loss/tree shape mismatch {loss.shape} vs {tree.shape}")
    loss = np.where(np.isin(loss, list(range(1, 25))), loss, 0).astype(np.uint8)

    canopy = (tree > CANOPY_LO) & (tree < CANOPY_HI)
    rows, cols = tree.shape[0] // CELL_PX, tree.shape[1] // CELL_PX
    shares = quarter_shares(canopy, rows, cols)
    passmap, pr, pc = mask_pass_by_quarter(pre["support_mask_sha256"])
    if (pr, pc) != (rows, cols):
        raise SystemExit(f"REFUSED: mask grid {(pr, pc)} != raster grid {(rows, cols)}")
    share_usable, full_usable = usable_cell_years(canopy, rows, cols, shares, passmap)

    diag = json.loads((BUILD / "Q4_FALLBACK_DIAGNOSTIC_27.json").read_text(encoding="utf-8"))
    for item in diag["by_year"]:
        y = int(item["year"])
        if y in YEARS:
            got = int(share_usable[y].sum())
            if got != int(item["usable_cells"]):
                raise SystemExit(f"REFUSED: Q4 share-usable mismatch in {y}: {got} != {item['usable_cells']}")

    sub, cell = count_labels(loss, canopy, full_usable)
    passed = bool(sub >= FLOOR and cell >= FLOOR)
    url = hansen_url("lossyear", float(aoi["center_lat"]), float(aoi["center_lon"]))
    record = {
        "who": "WorkBuddy agent on behalf of Zhao Hang",
        "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "what_read": ["Hansen GFC lossyear (counting only)", "support_mask.parquet",
                      "gx_reserved_27_treecover.tif", "valid.tif for 2019Q3-2024Q4 Q3/Q4"],
        "lossyear_paths_sha256": hashlib.sha256(loss.tobytes()).hexdigest(),
        "lossyear_source": url,
        "support_mask_sha256": pre["support_mask_sha256"],
        "governing_protocol": pre["governing_seal"],
        "governing_protocol_seq": pre["governing_seal_seq"],
        "zenodo_anchor_seq": pre["zenodo_anchor_seq"],
        "zenodo_doi": pre["zenodo_doi"],
        "subblock_years": sub,
        "cell_years": cell,
        "pass": passed,
        "action": "PROCEED_27_SCORING" if passed else "FALLBACK_TO_20",
        "note": ("No scores, spatial distribution, per-cell detail, or per-year breakdown "
                 "were computed or written. Fallback decision uses the main gate only."),
    }
    RECORD.write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n",
                      encoding="utf-8", newline="\n")
    print(json.dumps({"subblock_years": sub, "cell_years": cell, "pass": passed}))
    return 0


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        sys.exit(self_test())
    sys.exit(run())
