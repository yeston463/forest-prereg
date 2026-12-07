# forest-prereg — preregistration and evidence repository

Private repository. Contains protocols and audit evidence only: no raw imagery, no `lossyear` rasters, no model weights, no credentials, and no score outputs.

## Governing protocol

- **Effective file:** `ABLATION_CRITERIA_LOCKED_v1.7.json`
- **SHA-256:** `1a626bbf2bfe01bcfe28501a095a9a12a95ec8b161be04e8bd8a9f02e20b9b2e`
- Superseded but retained read-only: v1.5 (`ABLATION_CRITERIA_LOCKED.json`) and v1.6 (`ABLATION_CRITERIA_LOCKED_v1.6.json`).
- All revisions occurred before any label read, fallback count, model fit, or scoring.

## Contents

| Path | Purpose |
|---|---|
| `ABLATION_CRITERIA_LOCKED*.json`, `*.sha256` | Frozen protocols v1.5/v1.6/v1.7 and stable digests |
| `ABLATION_CRITERIA_LOCKED.md` | Explanatory version of the v1.5 protocol |
| `FREEZE_MANIFEST.jsonl` | Append-only, hash-chained ledger (seal, pending/resolved hashes, external anchors) |
| `DEVIATIONS.md` | Build-time deviations and pre-label audit errata |
| `OSF_PREREGISTRATION.md` | Paste-ready OSF preregistration text; not a proof of OSF submission |
| `ZENODO_ANCHOR.md` | Human-readable summary of the Zenodo external anchor |
| `ZENODO_UPLOAD_STATE.json`, `ZENODO_METADATA.json` | Publication receipt and deposition metadata (no token stored) |
| `attest/` | Archived `--verify` outputs, preflight records, and Zenodo anchor receipt |
| `build/`, `features/` | Build seals, provenance, Q4 diagnostic, and the unified support mask |
| `configs/` | #27 build config and sealed #20 fallback standby config |
| `append_freeze_manifest.py` | Append-only ledger tool; verifies seal and chain |
| `tools/` | Site check, build, provenance, guard-test, and protocol-revision scripts |

## External anchors

- Private GitHub repository: `https://github.com/yeston463/forest-prereg`. Server-side push times are recorded in `FREEZE_MANIFEST.jsonl` `PUSHED` records; client commit times are not used as anchors.
- Zenodo: DOI `10.5281/zenodo.24913390`, record `https://zenodo.org/records/24913390`, published `2026-12-07T03:10:02.485365+00:00`. The deposited ZIP SHA-256 is `ab550661568efa15eb176457aaee97c9833777954d7ae1484b5b700d4682e107`; the downloaded public copy matches byte-for-byte.
- The Zenodo ZIP contains a manifest snapshot ending at seq 40. The `EXTERNAL_ANCHOR` record (seq 41) was appended locally after publication so the deposited bytes remain immutable.

## Status at last anchor

- Build: 24/24 quarters sealed for #27; 73 rasters; `support_mask` 23,064 rows / 19,819 passing.
- Labels: `labels_read=NONE`.
- Scoring: `scoring=NOT_PERFORMED`.
- Fallback count: not yet run.
- Still pending hashes: `sample_list`, `operator_S_weights`.
- OSF registration: not asserted by the Zenodo anchor; must be recorded separately if still required.
- Earth Engine: Dynamic World and LandTrendr remain blocked by unregistered EE project; AEF uses GCS int8 COG and does not need EE.

## Verification

```bash
sha256sum -c ABLATION_CRITERIA_LOCKED_v1.7.sha256
python append_freeze_manifest.py --verify
```

`--verify` recomputes every `prev_sha256`, so deletion or modification of any intermediate ledger record breaks the chain. A `PENDING` artifact is reported only if no later `RESOLVED` record exists.

## Discipline

After v1.7, no rule changes are permitted before label read, fallback count, and scoring, except to record a proven implementation error in a new protocol version. Mechanical hash additions and external anchors are allowed.
