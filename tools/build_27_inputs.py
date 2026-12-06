"""Build entry for the ablation target site gx_reserved_27 (candidate #27).

Scope, frozen by ABLATION_CRITERIA_LOCKED.json v1.5 (seal d8b75018...):

  * builds S2 quarterly composites for 2019Q1-2024Q4 (24 quarters), 4-scene budget;
  * reads treecover2000 (static, label-free) and valid.tif (label-free) ONLY;
  * a process-level rasterio.open guard refuses any path containing "lossyear",
    in this process and in every build_composites.py subprocess;
  * writes BUILD_SEAL.json (sha256 of every input raster) and support_mask.parquet;
  * NEVER reads lossyear, never scores, never fits.

The label-count gate (label_count_gate in the frozen protocol) is a SEPARATE script and may
only run after this one has sealed.  Anything that scores is forbidden until that gate passes
AND the two external anchors exist (scoring_hold).

Usage
    python build_27_inputs.py preflight          # probes + guard proof, no downloads
    python build_27_inputs.py build              # composites + treecover + seal + support_mask
    python build_27_inputs.py seal               # recompute seal/support_mask from existing rasters
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(r"C:\Users\赵航\Desktop\forest")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SCR_DIR = Path(__file__).resolve().parent
REP = ROOT / "data" / "reports_v2" / "ablation_freeze_20261206"
CFG = REP / "configs" / "region_gx_reserved_27.yaml"
DATA = ROOT / "data" / "ablation_27" / "gx_reserved_27"
OUT = REP / "build"
LOCK = REP / "ABLATION_CRITERIA_LOCKED.json"
MANIFEST = REP / "FREEZE_MANIFEST.jsonl"

REGION = "gx_reserved_27"
YEARS = [2019, 2020, 2021, 2022, 2023, 2024]
QUARTERS = [f"{y}Q{q}" for y in YEARS for q in (1, 2, 3, 4)]
MAX_SCENES_PER_QUARTER = 4          # frozen compositing contract
CELL_PX = 64                        # 640 m cell at 10 m
MIN_VALID_PX = 16                   # mask_contract
MIN_SUB_CANOPY_SHARE = 0.50         # mask_contract
CANOPY_PCT = 50                     # treecover2000 >= 50 counts as canopy

# --------------------------------------------------------------------------- guard
GUARD_SRC = r'''
"""Process guard: no rasterio.open() may touch a lossyear raster."""
import json, os
_STATE = os.environ.get("ABL27_GUARD_STATE")

def _log(path):
    if not _STATE:
        return
    try:
        with open(_STATE, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"pid": os.getpid(), "path": str(path)}) + "\n")
    except OSError:
        pass

def _install():
    import rasterio
    if getattr(rasterio, "_abl27_guard", False):
        return
    _orig = rasterio.open
    def guarded(fp, *a, **k):
        name = str(fp).lower()
        if "lossyear" in name:
            _log(fp)
            raise PermissionError("ABL27 GUARD: refusing to open a lossyear raster: " + str(fp))
        return _orig(fp, *a, **k)
    rasterio.open = guarded
    rasterio._abl27_guard = True

_install()
'''


def install_guard() -> dict:
    """Install the guard here and export it to children via PYTHONPATH + sitecustomize."""
    guard_dir = REP / "build" / "_guard"
    guard_dir.mkdir(parents=True, exist_ok=True)
    state = REP / "build" / "_guard_attempts.jsonl"
    (guard_dir / "sitecustomize.py").write_text(GUARD_SRC, encoding="utf-8")
    os.environ["ABL27_GUARD_STATE"] = str(state)
    os.environ["PYTHONPATH"] = str(guard_dir) + os.pathsep + os.environ.get("PYTHONPATH", "")

    exec(compile(GUARD_SRC, str(guard_dir / "sitecustomize.py"), "exec"), {"__name__": "guard"})

    import rasterio  # noqa: F401  (guard patched it in the exec above)

    probe = "nonexistent/%s_lossyear.tif" % REGION
    fired = False
    try:
        rasterio.open(probe)
    except PermissionError:
        fired = True
    except Exception:
        fired = False
    if not fired:
        raise SystemExit("REFUSED: the lossyear guard did not fire on a probe path")
    return {"guard_dir": str(guard_dir.relative_to(ROOT)), "state": str(state.relative_to(ROOT)),
            "probe_blocked": True}


def guard_attempts() -> list[dict]:
    state = REP / "build" / "_guard_attempts.jsonl"
    if not state.exists():
        return []
    return [json.loads(l) for l in state.read_text(encoding="utf-8").splitlines() if l.strip()]


# --------------------------------------------------------------------------- frozen inputs
def check_freeze() -> dict:
    sys.path.insert(0, str(REP))
    from append_freeze_manifest import verify as verify_manifest  # type: ignore
    rc = verify_manifest()
    if rc != 0:
        raise SystemExit("REFUSED: freeze manifest verification failed")
    lock = json.loads(LOCK.read_text(encoding="utf-8"))
    if lock["status"] != "LOCKED":
        raise SystemExit("REFUSED: frozen protocol is not in LOCKED state")
    if lock["reserved_site"]["name"] != REGION:
        raise SystemExit(f"REFUSED: protocol names {lock['reserved_site']['name']}, not {REGION}")
    return {"lock_schema": lock["schema"],
            "lock_sha256": hashlib.sha256(LOCK.read_bytes()).hexdigest(),
            "scoring_hold": lock["scoring_hold"]["rule"]}


# --------------------------------------------------------------------------- preflight
CA_BUNDLE = SCR_DIR / "ca_merged.pem"


def prepare_tls() -> dict:
    """Egress here is a local MITM proxy: it intercepts some hosts and tunnels others.

    Python's default trust store (certifi) accepts the tunnelled hosts (S3) but rejects the
    intercepted ones (google), while the OS bundle does the opposite.  A merged bundle is the
    only configuration that reaches all of them, so pin it for this process and for every
    child (build_composites.py subprocesses inherit the environment).
    """
    info = {"bundle": None, "certs": 0}
    try:
        import certifi
        sysb = Path(r"C:/Users/赵航/.workbuddy-ai/system-ca-bundle.pem")
        parts = []
        if sysb.exists():
            parts.append(sysb.read_text(encoding="utf-8", errors="ignore"))
        parts.append(Path(certifi.where()).read_text(encoding="utf-8", errors="ignore"))
        merged = "\n".join(p.rstrip() for p in parts) + "\n"
        CA_BUNDLE.write_text(merged, encoding="utf-8", newline="\n")
        info.update({"bundle": str(CA_BUNDLE.relative_to(ROOT)),
                     "certs": merged.count("BEGIN CERTIFICATE")})
    except Exception as e:
        info["error"] = f"{type(e).__name__}: {e}"
        return info
    for var in ("SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE"):
        os.environ[var] = str(CA_BUNDLE)
    return info


def _bbox() -> list[float]:
    """WGS84 bbox of the 20 km AOI, matching the grid the builder will use."""
    import math
    cfg = load_cfg()
    lon, lat = float(cfg["pilot_aoi"]["center_lon"]), float(cfg["pilot_aoi"]["center_lat"])
    half = float(cfg["pilot_aoi"]["size_m"]) / 2.0
    dlat = half / 110_574.0
    dlon = half / (111_320.0 * math.cos(math.radians(lat)))
    return [lon - dlon, lat - dlat, lon + dlon, lat + dlat]


def load_cfg() -> dict:
    sys.path.insert(0, str(ROOT))
    from utils.config import load_config  # type: ignore
    return load_config(str(CFG))


def probe_stac_route() -> dict:
    """Probe the route build_composites.py actually uses: STAC search + COG range read.

    One search per year (Q3, the quarter the paper reads) is enough to prove the catalogue
    returns items for the whole 2019-2024 window; one ranged GET on a band proves the COG
    endpoint serves pixels rather than merely resolving DNS.
    """
    import requests
    cfg = load_cfg()
    src = cfg["source"]
    endpoint = src["stac_endpoint"].rstrip("/")
    bbox = _bbox()
    rec = {"product": "sentinel2_stac_cogs", "endpoint": endpoint,
           "collection": src["stac_collection"], "bbox": [round(v, 4) for v in bbox],
           "years": {}, "reachable": None}

    first_href = None
    for y in YEARS:
        body = {"collections": [src["stac_collection"]],
                "intersects": {"type": "Polygon", "coordinates": [[
                    [bbox[0], bbox[1]], [bbox[2], bbox[1]], [bbox[2], bbox[3]],
                    [bbox[0], bbox[3]], [bbox[0], bbox[1]]]]},
                "datetime": f"{y}-07-01T00:00:00Z/{y}-09-30T23:59:59Z",
                "limit": 8,
                "query": {"eo:cloud_cover": {"lt": src["max_cloud_cover_percent"]}}}
        try:
            r = requests.post(f"{endpoint}/search", json=body, timeout=45)
            feats = r.json().get("features", []) if r.status_code == 200 else []
            n = len(feats)
            tile = feats[0]["id"].split("_")[1] if feats else None
            has_scl = bool(feats and "scl" in feats[0].get("assets", {}))
            rec["years"][str(y)] = {"http": r.status_code, "items_q3": n,
                                    "tile": tile, "scl_asset": has_scl}
            if feats and first_href is None:
                first_href = (feats[0]["assets"].get("red") or {}).get("href")
        except Exception as e:
            rec["years"][str(y)] = {"error": f"{type(e).__name__}: {str(e)[:120]}"}

    years_ok = [y for y, v in rec["years"].items() if v.get("items_q3", 0) > 0]
    rec["years_with_items"] = years_ok
    rec["all_years_covered"] = len(years_ok) == len(YEARS)

    if first_href:
        try:
            h = requests.get(first_href, headers={"Range": "bytes=0-1023"}, timeout=45)
            rec["cog_range_read"] = {"http": h.status_code, "bytes": len(h.content),
                                     "href": first_href[:120]}
            rec["reachable"] = h.status_code in (200, 206) and len(h.content) > 0
        except Exception as e:
            rec["cog_range_read"] = {"error": f"{type(e).__name__}: {str(e)[:120]}"}
            rec["reachable"] = False
    else:
        rec["reachable"] = False
    rec["ok"] = bool(rec["all_years_covered"] and rec["reachable"])
    return rec


def probe_gee() -> dict:
    """Classify the Earth Engine failure instead of lumping every error together.

    TLS failure, missing credentials and an unregistered Cloud project need completely
    different remediation, so they must not be reported as one "unavailable".
    """
    rec = {"product": "earthengine", "project": os.environ.get("EE_PROJECT"), "reachable": None}
    try:
        import ee  # type: ignore
    except Exception as e:
        rec.update({"status": "SDK_MISSING", "error": str(e)[:120]})
        return rec
    try:
        if rec["project"]:
            ee.Initialize(project=rec["project"])
        else:
            ee.Initialize()
        rec.update({"status": "OK", "reachable": True})
        return rec
    except Exception as e:
        msg = str(e)
        rec["error"] = f"{type(e).__name__}: {msg[:200]}"
        if "Not signed up" in msg or "not registered" in msg:
            rec.update({"status": "BLOCKED_PROJECT_NOT_REGISTERED", "reachable": False,
                        "remediation": ("该账号有可用凭据（refresh_token 有效），但没有为 Earth Engine "
                                        "注册 Cloud 项目。需在 code.earthengine.google.com/register "
                                        "注册后 export EE_PROJECT=<project_id> 再跑 preflight。")})
        elif isinstance(e, Exception) and "SSL" in type(e).__name__:
            rec.update({"status": "BLOCKED_TLS", "reachable": False})
        else:
            rec.update({"status": "BLOCKED_OTHER", "reachable": False})
        return rec


def probe_gee_assets() -> dict:
    """Only meaningful once probe_gee() reports OK; otherwise skip rather than guess."""
    out = {"product": "gee_assets", "checked": False}
    import ee  # type: ignore
    try:
        if os.environ.get("EE_PROJECT"):
            ee.Initialize(project=os.environ["EE_PROJECT"])
        else:
            ee.Initialize()
    except Exception as e:
        out.update({"skipped": f"Earth Engine unavailable: {type(e).__name__}"})
        return out
    out["checked"] = True
    for name, cid in (("dynamic_world", "GOOGLE/DYNAMICWORLD/V1"),
                      ("aef", "GOOGLE/AEF/v1")):
        try:
            n = ee.ImageCollection(cid).filterDate("2019-01-01", "2024-12-31").size().getInfo()
            out[name] = {"collection": cid, "images_2019_2024": n, "readable": True}
        except Exception as e:
            out[name] = {"collection": cid, "readable": False,
                         "error": f"{type(e).__name__}: {str(e)[:120]}"}
    return out


def probe_landtrendr() -> dict:
    return {"product": "landtrendr", "reachable": None,
            "family": "LANDSAT",
            "status": "DOCUMENTATION_DEBT",
            "note": ("LandTrendr 属 Landsat 系（Landsat 5/7/8 Collection 2 L2），不是 Sentinel-2。"
                     "建图当日必须写全：传感器与集合、算法版本（LT-GEE 或 PyLandTrendr）、"
                     "参数（maxSegments/spikeThreshold/vertexCountOvershoot/preventOneYearRecovery/"
                     "recoveryThreshold/pctDrop2d/pctDrop3d/minObservationsNeeded）、"
                     "以及扰动年到 640 m 格-年的映射规则。"),
            "blocked_by": "Earth Engine 项目未注册（若走 LT-GEE）"}


def preflight() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    report = {
        "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "region": REGION,
        "config": str(CFG.relative_to(ROOT)),
        "quarters": {"n": len(QUARTERS), "first": QUARTERS[0], "last": QUARTERS[-1]},
        "max_scenes_per_quarter": MAX_SCENES_PER_QUARTER,
        "tls": prepare_tls(),
        "freeze": check_freeze(),
        "guard": install_guard(),
        "writes": [],
    }
    report["products"] = [probe_stac_route(), probe_gee(), probe_gee_assets(), probe_landtrendr()]

    need_gb = 3.5
    try:
        import shutil
        free_gb = round(shutil.disk_usage(ROOT).free / 1e9, 1)
    except Exception:
        free_gb = None
    report["disk"] = {"free_gb": free_gb, "required_gb_estimate": need_gb,
                      "ok": (free_gb is None or free_gb > need_gb)}

    stac = report["products"][0]
    gee = report["products"][1]
    report["readiness"] = {
        # the 24 Sentinel-2 composites need only the STAC route
        "composites": "READY" if (stac.get("ok") and report["disk"]["ok"]) else "BLOCKED",
        # the 7 arms need Dynamic World, AEF and LandTrendr on top of that
        "all_seven_arms": "READY" if (stac.get("ok") and gee.get("reachable") is True
                                      and report["disk"]["ok"]) else "BLOCKED",
        "blocking": [p["product"] for p in report["products"]
                     if p.get("product") in ("earthengine", "landtrendr")
                     and p.get("reachable") is not True],
    }
    report["verdict"] = ("PREFLIGHT_OK" if report["readiness"]["all_seven_arms"] == "READY"
                         else ("PREFLIGHT_COMPOSITES_ONLY"
                               if report["readiness"]["composites"] == "READY"
                               else "PREFLIGHT_BLOCKED"))

    path = OUT / "PREFLIGHT_27.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))
    print(f"\n[preflight] {report['verdict']} -> {path.relative_to(ROOT)}")
    # composites may be built on PREFLIGHT_COMPOSITES_ONLY; only the GEE arms wait
    return 0 if report["readiness"]["composites"] == "READY" else 2


# --------------------------------------------------------------------------- build
def run_composites() -> dict:
    log = OUT / "build_composites_27.log"
    cmd = [sys.executable, "scripts/build_composites.py", "--config", str(CFG),
           "--quarters", *QUARTERS, "--workers", "6",
           "--max-scenes-per-quarter", str(MAX_SCENES_PER_QUARTER), "--verify-legend"]
    t0 = time.time()
    with log.open("w", encoding="utf-8") as fh:
        fh.write(" ".join(cmd) + "\n\n")
        fh.flush()
        proc = subprocess.run(cmd, cwd=str(ROOT), stdout=fh, stderr=subprocess.STDOUT,
                              env=os.environ.copy())
    return {"cmd": " ".join(cmd[1:]), "returncode": proc.returncode,
            "log": str(log.relative_to(ROOT)), "wall_seconds": round(time.time() - t0, 1)}


def sha256_of(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_support_mask() -> dict:
    """640 m cells x year: valid_px (from valid.tif) and sub_canopy_share (static treecover)."""
    import numpy as np
    import pandas as pd
    import rasterio

    tree_path = DATA / "raw" / "hansen" / f"{REGION}_treecover.tif"
    if not tree_path.exists():
        raise SystemExit(f"REFUSED: treecover missing at {tree_path}")
    with rasterio.open(tree_path) as ds:
        tree = ds.read(1)
    h, w = tree.shape
    rows, cols = h // CELL_PX, w // CELL_PX

    canopy = (tree >= CANOPY_PCT).astype(np.uint16)
    canopy_cells = canopy[: rows * CELL_PX, : cols * CELL_PX] \
        .reshape(rows, CELL_PX, cols, CELL_PX).sum(axis=(1, 3))

    recs = []
    for q in QUARTERS:
        valid_path = DATA / "composites" / REGION / q / "valid.tif"
        if not valid_path.exists():
            raise SystemExit(f"REFUSED: missing composite for {q}: {valid_path}")
        with rasterio.open(valid_path) as ds:
            v = ds.read(1) > 0
        valid_cells = v[: rows * CELL_PX, : cols * CELL_PX] \
            .reshape(rows, CELL_PX, cols, CELL_PX).sum(axis=(1, 3))
        for r in range(rows):
            for c in range(cols):
                vp = int(valid_cells[r, c])
                share = float(canopy_cells[r, c]) / vp if vp else 0.0
                recs.append({"region": REGION, "cell_row": r, "cell_col": c,
                             "year": int(q[:4]), "quarter": q,
                             "valid_px": vp, "sub_canopy_share": round(share, 6),
                             "pass_mask": bool(vp >= MIN_VALID_PX
                                               and share >= MIN_SUB_CANOPY_SHARE)})
    df = pd.DataFrame(recs)
    out = OUT / "support_mask.parquet"
    df.to_parquet(out, index=False)
    return {"path": str(out.relative_to(ROOT)), "rows": int(len(df)),
            "pass_rows": int(df["pass_mask"].sum()), "sha256": sha256_of(out),
            "cell_px": CELL_PX, "min_valid_px": MIN_VALID_PX,
            "min_sub_canopy_share": MIN_SUB_CANOPY_SHARE}


def seal() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    install_guard()
    check_freeze()
    files = sorted(p for p in DATA.rglob("*.tif") if p.is_file())
    if not files:
        raise SystemExit("REFUSED: no rasters under " + str(DATA))
    forbidden = [str(p) for p in files if "lossyear" in p.name.lower()]
    if forbidden:
        raise SystemExit("REFUSED: lossyear raster present in the build tree: " + forbidden[0])

    rec = {
        "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "region": REGION,
        "n_rasters": len(files),
        "total_bytes": sum(p.stat().st_size for p in files),
        "rasters": [{"path": str(p.relative_to(ROOT)), "sha256": sha256_of(p),
                     "bytes": p.stat().st_size} for p in files],
        "guard": {"probe_blocked": True, "attempts": guard_attempts()},
        "lossyear_rasters_in_tree": 0,
        "scoring": "NOT_PERFORMED",
        "labels_read": "NONE",
    }
    (OUT / "BUILD_SEAL.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1),
                                         encoding="utf-8")
    mask = build_support_mask()
    (OUT / "SUPPORT_MASK.json").write_text(json.dumps(mask, ensure_ascii=False, indent=1),
                                           encoding="utf-8")
    print(json.dumps({"n_rasters": rec["n_rasters"], "support_mask": mask}, ensure_ascii=False,
                     indent=1))
    print("\n[next] support_mask 已落盘：先追加 RESOLVED 记录，再跑 label_count_gate，"
          "在此之前不得计算任何分数。")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["preflight", "build", "seal"])
    a = ap.parse_args()
    if a.action == "preflight":
        return preflight()
    if a.action == "seal":
        return seal()
    OUT.mkdir(parents=True, exist_ok=True)
    install_guard()
    check_freeze()
    res = run_composites()
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if res["returncode"] != 0:
        raise SystemExit(f"REFUSED: build_composites failed, see {res['log']}")
    return seal()


if __name__ == "__main__":
    sys.exit(main())
