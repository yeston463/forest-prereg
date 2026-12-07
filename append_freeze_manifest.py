"""Append a RESOLVED record to FREEZE_MANIFEST.jsonl. Never rewrites existing lines.

Usage:
    python append_freeze_manifest.py --verify
    python append_freeze_manifest.py --artifact support_mask --path features/support_mask.parquet
    python append_freeze_manifest.py --artifact operator_S_weights --path features/operator_S_weights.npz

Rules enforced here:
  * the frozen JSON is never touched (its sha256 must still match the latest SEALED record);
  * the manifest is opened in append mode only;
  * a PENDING record for the same artifact must exist before a RESOLVED record is added;
  * from seq 9 onward every record carries prev_sha256 = sha256(previous raw line, without
    the trailing newline), so any edit or deletion in the middle breaks the chain.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "FREEZE_MANIFEST.jsonl"
LOCK = HERE / "ABLATION_CRITERIA_LOCKED.json"
CHAIN_START_SEQ = 9


def sha256_of(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_line(line: str) -> str:
    return hashlib.sha256(line.encode("utf-8")).hexdigest()


def raw_lines() -> list[str]:
    if not MANIFEST.exists():
        sys.exit("manifest missing")
    return [ln for ln in MANIFEST.read_text(encoding="utf-8").split("\n") if ln.strip()]


def load() -> list[dict]:
    return [json.loads(ln) for ln in raw_lines()]


def verify() -> int:
    recs = load()
    lines = raw_lines()
    ok = True

    seals = [r for r in recs if r["status"] == "SEALED"]
    if not seals:
        print("FAIL: no SEALED record")
        return 1
    seal = max(seals, key=lambda r: r["seq"])
    # The governing protocol is a NEW FILE after the first build (v1.5 change_control), so its
    # path comes from the SEALED record itself rather than a hardcoded v1.5 filename.
    lock_path = HERE / seal.get("path", LOCK.name)
    if not lock_path.exists():
        print(f"FAIL: sealed protocol file missing: {lock_path}")
        return 1
    got = sha256_of(lock_path)
    if got != seal["sha256"]:
        print(f"FAIL: frozen file changed\n  on disk {got}\n  sealed  {seal['sha256']} (seq {seal['seq']})")
        ok = False
    else:
        print(f"seal OK  seq={seal['seq']}  {got}  file={lock_path.name}")

    chained = [(i, r) for i, r in enumerate(recs) if r.get("prev_sha256")]
    if not chained:
        print("WARN: no chained records yet (chain starts at seq %d)" % CHAIN_START_SEQ)
    else:
        broken = 0
        for i, r in chained:
            prev_actual = sha256_line(lines[i - 1]) if i > 0 else None
            if prev_actual != r["prev_sha256"]:
                broken += 1
                print(f"CHAIN FAIL at seq {r['seq']}: prev_sha256 mismatch")
        if broken:
            ok = False
        else:
            print(f"chain OK  {len(chained)} chained records, head={chained[-1][1]['seq']}")

    retired = [r["seq"] for r in recs if r["status"] == "RETIRED"]
    superseded = [r["seq"] for r in seals if r["seq"] != seal["seq"]]
    # A PENDING record stays in the ledger for ever (the ledger is append-only), so "pending"
    # must mean "has a PENDING record and no later RESOLVED one", not "has a PENDING record".
    resolved = {r["artifact"] for r in recs if r["status"] == "RESOLVED"}
    pending = [r["artifact"] for r in recs
               if r["status"] == "PENDING" and r["artifact"] not in resolved]
    if superseded:
        print(f"superseded seals: {superseded}")
    if retired:
        print(f"retired: {retired}")
    print(f"pending  {sorted(set(pending)) if pending else 'none'}")
    return 0 if ok else 1


def append(artifact: str, path: str, note: str | None = None) -> int:
    recs = load()
    lines = raw_lines()
    if not any(r["artifact"] == artifact and r["status"] == "PENDING" for r in recs):
        sys.exit(f"no PENDING record for {artifact}; refusing to invent one")
    p = Path(path) if Path(path).is_absolute() else (HERE / path)
    if not p.exists():
        sys.exit(f"artifact not found: {p}")
    rec = {
        "seq": max(r["seq"] for r in recs) + 1,
        "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "artifact": artifact,
        "path": path,
        "sha256": sha256_of(p),
        "status": "RESOLVED",
        "note": note or "appended after seal; frozen JSON untouched",
        "prev_sha256": sha256_line(lines[-1]),
    }
    with MANIFEST.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(json.dumps(rec, ensure_ascii=False))
    return 0


def append_event(artifact: str, status: str, path: str, sha256: str, note: str) -> int:
    """Append a non-artifact record (PREFLIGHT / PUSHED / ANCHORED ...) preserving the chain.

    Artifacts go through append() because they must have a PENDING record first.  Events are
    not artifacts: a preflight attestation or an external anchor has no pending state, so it
    is recorded with an explicit caller-supplied digest instead of a file that must exist.
    """
    recs = load()
    lines = raw_lines()
    rec = {
        "seq": max(r["seq"] for r in recs) + 1,
        "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "artifact": artifact,
        "path": path,
        "sha256": sha256,
        "status": status,
        "note": note,
        "prev_sha256": sha256_line(lines[-1]),
    }
    with MANIFEST.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(json.dumps(rec, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--artifact")
    ap.add_argument("--path")
    ap.add_argument("--note")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--event", action="store_true", help="append a non-artifact record")
    ap.add_argument("--status")
    ap.add_argument("--sha256")
    a = ap.parse_args()
    if a.verify:
        sys.exit(verify())
    if a.event:
        if not (a.artifact and a.status and a.path and a.sha256):
            ap.error("--event needs --artifact --status --path --sha256")
        sys.exit(append_event(a.artifact, a.status, a.path, a.sha256, a.note or ""))
    if not (a.artifact and a.path):
        ap.error("need --artifact and --path, or --verify, or --event")
    sys.exit(append(a.artifact, a.path, a.note))
