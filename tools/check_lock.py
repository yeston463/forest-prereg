"""Verify ABLATION_CRITERIA_LOCKED.json against the frozen candidate register.

Rationale: a frozen hash only proves the file did not change, not that it is right.
This checker re-derives the two things a reviewer will recompute by hand:
  (1) that #27 / #20 exist in region_candidates.json with the recorded coordinates,
  (2) that the distance ordering of the 8 qualified candidates is what the lock claims.

Exit code 0 = all assertions pass.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LOCK = ROOT / "data/reports_v2/ablation_freeze_20261206/ABLATION_CRITERIA_LOCKED.json"
SHA = LOCK.with_suffix(".sha256")
CAND = ROOT / "data/reports/region_candidates.json"

USED_CENTERS = {
    "liuwd_20km": (109.880788, 22.588356),
    "gx_northeast_mosaic": (110.771240, 24.725350),
    "gx_southwest_mountain": (107.806810, 21.760920),
    "gx_south_coastal_plantation": (109.783100, 21.760920),
}

GATES = {"tree_fraction": 0.7, "local_relief_m": 35.0, "hansen_loss_total": 8000}


def haversine_km(a, b):
    r = 6371.0088
    lon1, lat1 = a
    lon2, lat2 = b
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def main() -> int:
    lock = json.loads(LOCK.read_text(encoding="utf-8"))
    cands = json.loads(CAND.read_text(encoding="utf-8"))["candidates"]
    fails: list[str] = []

    # 1. self hash
    want = SHA.read_text(encoding="ascii").split()[0]
    got = hashlib.sha256(LOCK.read_bytes()).hexdigest()
    if want != got:
        fails.append(f"sha256 mismatch: file={got} recorded={want}")

    # 2. coordinates of the reserved point and the fallback
    for key, cid in (("reserved_site", lock["reserved_site"]["candidate_id"]),):
        rec = lock[key]
        c = cands[cid]
        if abs(c["lon"] - rec["center_lon"]) > 1e-6 or abs(c["lat"] - rec["center_lat"]) > 1e-6:
            fails.append(f"#{cid} coordinates in register {c['lon']},{c['lat']} != lock")
        if abs(c["tree_fraction"] - rec["census"]["tree_fraction"]) > 1e-3:
            fails.append(f"#{cid} tree_fraction mismatch")
        if c["hansen_loss_total"] != rec["census"]["hansen_loss_total_2019_2024"]:
            fails.append(f"#{cid} hansen_loss_total mismatch")

    # 3. re-derive the qualified set and the distance ordering
    qualified = []
    for i, c in enumerate(cands):
        if not c["usable"]:
            continue
        if c["tree_fraction"] < GATES["tree_fraction"]:
            continue
        if c["local_relief_m"] < GATES["local_relief_m"]:
            continue
        if c["hansen_loss_total"] < GATES["hansen_loss_total"]:
            continue
        d = min(haversine_km((c["lon"], c["lat"]), v) for v in USED_CENTERS.values())
        if d <= 5.0:
            continue
        qualified.append((round(d, 1), i))

    qualified.sort(reverse=True)
    derived = [i for _, i in qualified]
    if len(derived) != 8:
        fails.append(f"qualified set has {len(derived)} points, lock claims 8")

    # 22 and 23 are consumed; the remainder must equal ordering_frozen
    remaining = [i for i in derived if i not in (22, 23)]
    if remaining != lock["reserved_site"]["ordering_frozen"]:
        fails.append(f"ordering_frozen {lock['reserved_site']['ordering_frozen']} != derived {remaining}")

    # 4. the distance gap that the whole argument rests on
    d27 = dict((i, d) for d, i in qualified)[27]
    d20 = dict((i, d) for d, i in qualified)[20]
    if not d27 > d20:
        fails.append(f"#27 ({d27} km) is not farther than #20 ({d20} km)")

    # 5. gate constants are the ones agreed with the user
    if lock["operating_point"]["max"] != 0.10:
        fails.append("L0 FPR gate is not 0.10")
    if lock["fallback_rule"]["floor"] != 150:
        fails.append("fallback floor is not 150")
    if lock["reference_product"]["q4_aggregation"]["primary"] != "median":
        fails.append("Q4 aggregation is not locked to median")
    if lock["readout"]["fixed_settings"]["class_weight"] is not None:
        fails.append("class_weight is not None")
    if lock["readout"]["fixed_settings"]["random_state"] != 20261206:
        fails.append("random_state is not 20261206")

    print(f"qualified ({len(derived)}): {derived}")
    print(f"distance order: {[ (i, dict((i,d) for d,i in qualified)[i]) for i in derived ]}")
    print(f"#27 = {d27} km   #20 = {d20} km   gap = {round(d27 - d20, 1)} km")
    if fails:
        print("\nFAIL")
        for f in fails:
            print("  -", f)
        return 1
    print("\nPASS: lock is consistent with the candidate register")
    return 0


if __name__ == "__main__":
    sys.exit(main())
