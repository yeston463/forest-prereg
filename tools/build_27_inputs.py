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
def governing_lock() -> Path:
    """Resolve the governing protocol from the latest SEALED manifest record.

    v1.5's change_control requires a NEW file after the first build, so a hardcoded
    ABLATION_CRITERIA_LOCKED.json would silently consult a superseded protocol.
    """
    seals = [json.loads(l) for l in MANIFEST.read_text(encoding="utf-8").splitlines()
             if l.strip() and json.loads(l).get("status") == "SEALED"]
    if not seals:
        raise SystemExit("REFUSED: no SEALED protocol record")
    seal = max(seals, key=lambda r: r["seq"])
    return REP / seal["path"]


def check_freeze() -> dict:
    sys.path.insert(0, str(REP))
    from append_freeze_manifest import verify as verify_manifest  # type: ignore
    rc = verify_manifest()
    if rc != 0:
        raise SystemExit("REFUSED: freeze manifest verification failed")
    lock_path = governing_lock()
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    if lock["status"] != "LOCKED":
        raise SystemExit("REFUSED: frozen protocol is not in LOCKED state")
    if lock["reserved_site"]["name"] != REGION:
        raise SystemExit(f"REFUSED: protocol names {lock['reserved_site']['name']}, not {REGION}")
    return {"lock_file": lock_path.name,
            "lock_schema": lock["schema"],
            "lock_sha256": hashlib.sha256(lock_path.read_bytes()).hexdigest(),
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
    for var in ("SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE",
                "GDAL_CURL_CA_BUNDLE", "PIP_CERT"):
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


def probe_aef_gcs() -> dict:
    """AEF through the route the arm actually uses: the GCS int8 COGs, not Earth Engine.

    utils/aef_client.py:46 reads https://storage.googleapis.com/alphaearth_foundations/
    with rasterio/vsicurl and dequantises int8 itself, so this arm does NOT need an Earth
    Engine project.  The probe therefore checks the three things it does need: the local
    tile index, a tile for every year over this grid, and one decodable window.
    """
    rec: dict = {"product": "aef_gcs", "route": "gcs_cog_vsicurl",
                 "earth_engine_required": False, "reachable": None}
    try:
        import requests
        sys.path.insert(0, str(ROOT))
        from utils.aef_client import AEF_YEARS, load_tile_index, tiles_for_grid
        from utils.geo import build_grid

        cfg = load_cfg()
        aoi = cfg["pilot_aoi"]
        grid = build_grid(float(aoi["center_lon"]), float(aoi["center_lat"]),
                          float(aoi["size_m"]), crs_epsg=aoi.get("crs_epsg") or None,
                          resolution_m=float(cfg["bands"]["analysis_resolution_m"]))
        index_file = ROOT / "data" / "raw" / "aef" / "aef_index.parquet"
        if not index_file.exists():
            rec.update({"reachable": False, "error": "tile index missing: %s" % index_file})
            return rec
        tiles = load_tile_index(index_file, years=AEF_YEARS)
        rec["index"] = {"path": str(index_file.relative_to(ROOT)),
                        "sha256": sha256_of(index_file),
                        "rows_2019_2024": int(len(tiles))}
        per_year = {}
        first_url = None
        for y in AEF_YEARS:
            try:
                t = tiles_for_grid(tiles, grid, region=REGION, year=y)[0]
                h = requests.head(t.url, timeout=40, allow_redirects=True)
                per_year[str(y)] = {"http": h.status_code,
                                    "bytes": h.headers.get("Content-Length"),
                                    "etag": (h.headers.get("ETag") or "").strip('"'),
                                    "tile_id": t.tile_id}
                if first_url is None and h.status_code == 200:
                    first_url = t.url
            except Exception as e:
                per_year[str(y)] = {"error": "%s: %s" % (type(e).__name__, str(e)[:100])}
        rec["years"] = per_year
        rec["years_ok"] = [y for y, v in per_year.items() if v.get("http") == 200]

        if first_url:
            import numpy as np
            import rasterio
            from utils.raster_io import vsicurl_env
            try:
                with vsicurl_env(timeout_s=120, verify_tls=False):
                    with rasterio.open(first_url) as src:
                        win = src.read(1, window=((4000, 4064), (4000, 4064)),
                                       masked=False, fill_value=-128)
                        rec["window_read"] = {"ok": True, "width": int(src.width),
                                              "height": int(src.height),
                                              "bands": int(src.count), "dtype": src.dtypes[0],
                                              "bytes": int(win.size)}
            except Exception as e:
                rec["window_read"] = {"ok": False,
                                      "error": "%s: %s" % (type(e).__name__, str(e)[:120])}
        ok = (len(rec.get("years_ok", [])) == len(AEF_YEARS)
              and rec.get("window_read", {}).get("ok") is True)
        rec["reachable"] = bool(ok)
        rec["status"] = "READY" if ok else "BLOCKED"
    except Exception as e:
        rec.update({"reachable": False, "status": "BLOCKED",
                    "error": "%s: %s" % (type(e).__name__, str(e)[:160])})
    return rec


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
    report["products"] = [probe_stac_route(), probe_aef_gcs(), probe_gee(),
                          probe_gee_assets(), probe_landtrendr()]

    need_gb = 3.5
    try:
        import shutil
        free_gb = round(shutil.disk_usage(ROOT).free / 1e9, 1)
    except Exception:
        free_gb = None
    report["disk"] = {"free_gb": free_gb, "required_gb_estimate": need_gb,
                      "ok": (free_gb is None or free_gb > need_gb)}

    stac, aef, gee = report["products"][0], report["products"][1], report["products"][2]
    # Readiness is per arm, because the seven arms do not share a dependency.  AEF reaches the
    # same product through GCS rather than Earth Engine (utils/aef_client.py:46), so lumping it
    # with Dynamic World and LandTrendr overstated the blocker.
    arms = {
        "F3_dNBR": {"needs": "sentinel2_cogs", "ready": bool(stac.get("ok"))},
        "I0_U_S": {"needs": "sentinel2_cogs", "ready": bool(stac.get("ok"))},
        "TemporalMAE": {"needs": "sentinel2_cogs", "ready": bool(stac.get("ok"))},
        "AEF": {"needs": "gcs_cog_vsicurl (no Earth Engine)", "ready": bool(aef.get("reachable"))},
        "DynamicWorld": {"needs": "earth_engine", "ready": gee.get("reachable") is True},
        "LandTrendr": {"needs": "earth_engine (Landsat family)",
                       "ready": gee.get("reachable") is True},
    }
    report["readiness"] = {
        "composites": "READY" if (stac.get("ok") and report["disk"]["ok"]) else "BLOCKED",
        "arms": arms,
        "arms_ready": sorted(k for k, v in arms.items() if v["ready"]),
        "arms_blocked": sorted(k for k, v in arms.items() if not v["ready"]),
        "all_seven_arms": ("READY" if all(v["ready"] for v in arms.values())
                           else "PARTIAL"),
        "blocking": sorted({v["needs"] for k, v in arms.items() if not v["ready"]}),
    }
    report["verdict"] = ("PREFLIGHT_OK" if not report["readiness"]["arms_blocked"]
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
def fetch_treecover() -> dict:
    """Fetch ONLY treecover2000 for #27.  lossyear is never requested.

    Hansen is served from a public GCS bucket, so this needs no Earth Engine project (which
    is currently the blocked dependency).  The layer list is passed explicitly as a single
    element: hansen_on_grid defaults to ("lossyear", "treecover2000") and would otherwise pull
    the label raster, which the guard would then refuse.
    """
    import numpy as np
    sys.path.insert(0, str(ROOT))
    prepare_tls()
    from utils.geo import build_grid
    from utils.public_rasters import hansen_on_grid
    from utils.raster_io import write_cog

    cfg = load_cfg()
    aoi = cfg["pilot_aoi"]
    # Re-running the build must not silently replace a sealed input: if the raster is already
    # on disk, its hash is returned and no request is made.  A resume therefore cannot change
    # the treecover bytes that the mask was computed against.
    existing = DATA / "raw" / "hansen" / f"{REGION}_treecover.tif"
    if existing.exists():
        return {"path": str(existing.relative_to(ROOT)), "sha256": sha256_of(existing),
                "bytes": existing.stat().st_size, "reused": True,
                "layers_requested": ["treecover2000"]}
    # The GDAL/schannel backend on this machine cannot open a CA bundle living under a
    # non-ASCII profile path ("C:\Users\赵航"), and vsicurl_env forces GDAL_HTTP_CAINFO to
    # certifi's copy. The dev regions therefore carry source.tls_verify: false, and #27 must
    # use the same acquisition path rather than a stricter one, or its inputs would not be
    # comparable to the ones the transfer was validated on.
    verify_tls = bool(cfg["source"].get("tls_verify", True))
    grid = build_grid(float(aoi["center_lon"]), float(aoi["center_lat"]), float(aoi["size_m"]),
                      crs_epsg=aoi.get("crs_epsg") or None,
                      resolution_m=float(cfg["bands"]["analysis_resolution_m"]))
    layers = hansen_on_grid(grid, layers=("treecover2000",), verify_tls=verify_tls)
    tree = layers["treecover2000"].astype(np.uint16)
    out = DATA / "raw" / "hansen" / f"{REGION}_treecover.tif"
    write_cog(out, tree, grid, dtype="uint16", nodata=0, descriptions=["treecover2000"])
    stray = [str(p) for p in (DATA / "raw" / "hansen").glob("*lossyear*")]
    if stray:
        raise SystemExit("REFUSED: a lossyear raster appeared in the build tree: " + stray[0])
    return {"path": str(out.relative_to(ROOT)), "shape": list(tree.shape),
            "sha256": sha256_of(out), "bytes": out.stat().st_size,
            "layers_requested": ["treecover2000"],
            "tls_verified": verify_tls,
            "canopy_px_ge50": int((tree >= CANOPY_PCT).sum())}


def quarter_complete(q: str) -> bool:
    """A quarter counts as done only when all three staged outputs are present.

    The builder writes reflectance/n_obs/valid through .partial + os.replace, so a file that
    exists is complete by construction; requiring all three also rejects a quarter that died
    between the first and the last replace.
    """
    d = DATA / "composites" / REGION / q
    return all((d / n).exists() for n in ("reflectance.tif", "n_obs.tif", "valid.tif"))


def run_composites(only_missing: bool = True) -> dict:
    log = OUT / "build_composites_27.log"
    todo = [q for q in QUARTERS if not quarter_complete(q)] if only_missing else list(QUARTERS)
    done = [q for q in QUARTERS if quarter_complete(q)]
    if not todo:
        return {"cmd": None, "returncode": 0, "log": str(log.relative_to(ROOT)),
                "wall_seconds": 0.0, "quarters_built_now": [], "quarters_already_present": done}
    cmd = [sys.executable, "scripts/build_composites.py", "--config", str(CFG),
           "--quarters", *todo, "--workers", "6",
           "--max-scenes-per-quarter", str(MAX_SCENES_PER_QUARTER), "--verify-legend"]
    t0 = time.time()
    with log.open("a", encoding="utf-8") as fh:
        fh.write("\n\n=== %s resume run: %d quarter(s) to build, %d already present ===\n"
                 % (datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), len(todo), len(done)))
        fh.write(" ".join(cmd) + "\n\n")
        fh.flush()
        proc = subprocess.run(cmd, cwd=str(ROOT), stdout=fh, stderr=subprocess.STDOUT,
                              env=os.environ.copy())
    return {"cmd": " ".join(cmd[1:]), "returncode": proc.returncode,
            "log": str(log.relative_to(ROOT)), "wall_seconds": round(time.time() - t0, 1),
            "quarters_built_now": todo, "quarters_already_present": done}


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
    missing = []
    for q in QUARTERS:
        valid_path = DATA / "composites" / REGION / q / "valid.tif"
        if not valid_path.exists():
            # A quarter with no scene under the frozen cloud ceiling produces no composite.
            # 2020Q1 is exactly that case (0 scenes at <65%, 2 at <80%, 36 at <100%).  Raising
            # the ceiling is forbidden by build_scope.compositing_contract, so the quarter is
            # kept in the mask with zero valid pixels rather than silently dropped.
            missing.append(q)
            for r in range(rows):
                for c in range(cols):
                    recs.append({"region": REGION, "cell_row": r, "cell_col": c,
                                 "year": int(q[:4]), "quarter": q,
                                 "valid_px": 0, "sub_canopy_share": 0.0,
                                 "pass_mask": False, "composite_present": False})
            continue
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
                                               and share >= MIN_SUB_CANOPY_SHARE),
                             "composite_present": True})
    df = pd.DataFrame(recs)
    out = OUT / "support_mask.parquet"
    df.to_parquet(out, index=False)
    by_q = df.groupby("quarter")["valid_px"].max()
    zero_valid = sorted(q for q, v in by_q.items() if int(v) == 0)
    return {"path": str(out.relative_to(ROOT)), "rows": int(len(df)),
            "pass_rows": int(df["pass_mask"].sum()), "sha256": sha256_of(out),
            "cell_px": CELL_PX, "min_valid_px": MIN_VALID_PX,
            "min_sub_canopy_share": MIN_SUB_CANOPY_SHARE,
            "quarters_requested": len(QUARTERS),
            "quarters_with_composite": len(QUARTERS) - len(missing),
            "quarters_without_composite": missing,
            "quarters_zero_valid": zero_valid,
            "note_missing": ("该季度在冻结云量上限下无可用景，按 build_scope.compositing_contract "
                             "不得放宽上限，故保留在掩膜中、valid_px=0、pass_mask=false；"
                             "T_pair_yoy 只用 Q4（回退 Q3），主读出不受影响。")}


def _cell_counts(mask: "np.ndarray", rows: int, cols: int) -> "np.ndarray":
    """Sum a boolean raster into 640 m cells, C order, matching the readout's to_cells()."""
    return (mask[: rows * CELL_PX, : cols * CELL_PX]
            .reshape(rows, CELL_PX, cols, CELL_PX).sum(axis=(1, 3)).reshape(-1))


def q4_fallback_diagnostic() -> dict:
    """Per-year Q4 availability and the {Y-1}Q4 -> {Y-1}Q3 fallback rate for #27.

    Replicates the reference selection of T_pair_yoy exactly as the readout implements it
    (utils/bitemporal_detector.py:602, data/scratch/bitemporal_external_20261206/
    03_build_features_FIXED.py:208): a cell takes {Y-1}Q4 when the canopy-valid share is
    >= 0.25, otherwise {Y-1}Q3, otherwise it is unusable.

    Reads treecover + valid.tif only.  No lossyear, no scores: this is support accounting,
    so it is admissible before the label-count gate.
    """
    import numpy as np
    import rasterio

    CANOPY_LO, CANOPY_HI = 30, 255          # the readout's canopy mask
    MIN_REF_SHARE = 0.25                    # 03_build_features_FIXED.py:43

    tree_path = DATA / "raw" / "hansen" / f"{REGION}_treecover.tif"
    with rasterio.open(tree_path) as ds:
        tc = ds.read(1)
    h, w = tc.shape
    rows, cols = h // CELL_PX, w // CELL_PX
    canopy = (tc > CANOPY_LO) & (tc < CANOPY_HI)
    canopy_cells = _cell_counts(canopy, rows, cols).astype(np.float64)
    denom = np.maximum(canopy_cells, 1.0)

    share: dict[str, "np.ndarray"] = {}
    present: dict[str, bool] = {}
    pixel_fraction: dict[str, float] = {}
    for q in QUARTERS:
        vpath = DATA / "composites" / REGION / q / "valid.tif"
        present[q] = vpath.exists()
        if not present[q]:
            continue
        with rasterio.open(vpath) as ds:
            v = ds.read(1) > 0
        share[q] = _cell_counts(canopy & v, rows, cols).astype(np.float64) / denom
        mpath = DATA / "composites" / REGION / q / "meta.json"
        if mpath.exists():
            pixel_fraction[q] = json.loads(mpath.read_text(encoding="utf-8")) \
                .get("valid_pixel_fraction")

    years = []
    for y in YEARS:
        rec: dict = {"year": y, "target_quarter": f"{y}Q4",
                     "target_q4_present": present.get(f"{y}Q4", False),
                     "target_q4_valid_pixel_fraction": pixel_fraction.get(f"{y}Q4")}
        ref_q4, ref_q3 = f"{y-1}Q4", f"{y-1}Q3"
        chosen = np.full(rows * cols, -1, dtype=int)
        order = [q for q in (ref_q4, ref_q3) if q in share]
        for i, q in enumerate(order):
            chosen[(chosen < 0) & (share[q] >= MIN_REF_SHARE)] = i
        target_ok = (share[f"{y}Q4"] >= MIN_REF_SHARE) if f"{y}Q4" in share \
            else np.zeros(rows * cols, dtype=bool)
        usable = (chosen >= 0) & target_ok
        rec.update({
            "reference_candidates_available": order,
            "reference_from_q4_cells": int((chosen == 0).sum()) if order else 0,
            "reference_from_q3_cells": int((chosen == 1).sum()) if len(order) > 1 else 0,
            "reference_unusable_cells": int((chosen < 0).sum()),
            "target_q4_cells_passing": int(target_ok.sum()),
            "usable_cells": int(usable.sum()),
            "fallback_triggered": bool(len(order) > 1 and (chosen == 1).any()),
        })
        if f"{y}Q4" in share:
            s = share[f"{y}Q4"]
            rec["target_q4_share_median"] = round(float(np.median(s)), 4)
            rec["target_q4_cells_ge_0p25"] = int((s >= MIN_REF_SHARE).sum())
        years.append(rec)

    by_quarter = {q: {"present": present[q],
                      "valid_pixel_fraction": pixel_fraction.get(q),
                      "cells_ge_0p25": (int((share[q] >= MIN_REF_SHARE).sum())
                                        if q in share else None)}
                  for q in QUARTERS}

    fallback_years = [r["year"] for r in years if r["fallback_triggered"]]
    unusable_years = [r["year"] for r in years if r["usable_cells"] == 0]
    return {
        "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "region": REGION,
        "purpose": "T_pair_yoy 的 Q4→Q3 回退频率；封存前披露，不参与判定",
        "reads": ["treecover2000 (static)", "composites/*/valid.tif"],
        "reads_labels": False,
        "canopy_rule": f"treecover2000 > {CANOPY_LO} and < {CANOPY_HI} (readout's canopy mask)",
        "min_reference_share": MIN_REF_SHARE,
        "target_years_scorable": [r["year"] for r in years if r["usable_cells"] > 0],
        "years_with_fallback": fallback_years,
        "years_unusable": unusable_years,
        "by_year": years,
        "by_quarter": by_quarter,
        "note_zh": ("回退是逐格发生的，不是逐年：同一目标年可以一部分格用 {Y-1}Q4、另一部分格回退到 "
                    "{Y-1}Q3。因此『触发回退的年份』指该年至少有一个格回退。"
                    "2019 年没有 2018 年的合成（不在冻结的 24 季窗口内），故其参照不可用、不可评分，"
                    "与协议中『I0 的年份为 T_pair_yoy 可达者』一致。"),
    }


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

    # Everything the build depended on that is not a raster, hashed so the record is checkable.
    resolved = load_cfg()
    side_inputs = {}
    for name, path in (("config_raw", CFG),
                       ("q4_fallback_diagnostic", OUT / "Q4_FALLBACK_DIAGNOSTIC_27.json"),
                       ("input_provenance", OUT / "INPUT_PROVENANCE_27.json"),
                       ("deviations", REP / "DEVIATIONS.md"),
                       ("preflight", OUT / "PREFLIGHT_27.json")):
        side_inputs[name] = ({"path": str(path.relative_to(ROOT)), "sha256": sha256_of(path)}
                             if path.exists() else {"path": str(path.relative_to(ROOT)),
                                                    "sha256": None, "status": "ABSENT"})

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
        "resolved_params": {
            "window_t": int(resolved["dataset"]["window_t"]),
            "window_stride": int(resolved["dataset"]["window_stride"]),
            "patch_px": int(resolved["dataset"]["patch_px"]),
            "max_cloud_cover_percent": resolved["source"].get("max_cloud_cover_percent"),
            "tls_verify": resolved["source"].get("tls_verify"),
            "composite_aggregator": resolved["composite"].get("aggregator"),
            "note_zh": ("window_stride 取 2 而非基线的 4，见 DEVIATIONS.md 的 N2；"
                        "tls_verify=false 的补偿控制见 input_provenance。"),
        },
        "side_inputs": side_inputs,
    }
    (OUT / "BUILD_SEAL.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1),
                                         encoding="utf-8")
    mask = build_support_mask()
    (OUT / "SUPPORT_MASK.json").write_text(json.dumps(mask, ensure_ascii=False, indent=1),
                                           encoding="utf-8")
    print(json.dumps({"n_rasters": rec["n_rasters"], "resolved_params": rec["resolved_params"],
                      "support_mask": mask}, ensure_ascii=False, indent=1))
    print("\n[next] support_mask 已落盘：先追加 RESOLVED 记录，再跑 label_count_gate，"
          "在此之前不得计算任何分数。")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["preflight", "build", "composites", "treecover",
                                       "q4diag", "seal"])
    a = ap.parse_args()
    if a.action == "preflight":
        return preflight()
    if a.action == "treecover":
        print(json.dumps(fetch_treecover(), ensure_ascii=False, indent=1))
        return 0
    if a.action == "q4diag":
        OUT.mkdir(parents=True, exist_ok=True)
        install_guard()
        rec = q4_fallback_diagnostic()
        path = OUT / "Q4_FALLBACK_DIAGNOSTIC_27.json"
        path.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(rec, ensure_ascii=False, indent=1))
        print(f"\n[q4diag] -> {path.relative_to(ROOT)}")
        return 0
    if a.action == "seal":
        return seal()
    OUT.mkdir(parents=True, exist_ok=True)
    install_guard()
    check_freeze()
    print(json.dumps(fetch_treecover(), ensure_ascii=False, indent=1))
    res = run_composites()
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if res["returncode"] != 0:
        raise SystemExit(f"REFUSED: build_composites failed, see {res['log']}")
    if a.action == "composites":
        # seal is deliberately NOT called here: the Q4/Q3 fallback diagnostic must be
        # computed and disclosed before the mask is sealed.
        return 0
    return seal()


if __name__ == "__main__":
    sys.exit(main())
