# forest-prereg — preregistration and evidence repository

Private repository. Protocols and audit evidence only: no raw imagery, no `lossyear` rasters, no model weights, no credentials, no score outputs, and no per-cell label detail.

## Governing protocol

- **Effective file:** `ABLATION_CRITERIA_LOCKED_v1.8.json`
- **SHA-256:** `c55f4537c93dc8b1ffe8bbb20e0162a1874789308cc926c03fc070b4ec86b8fd`
- v1.8 changes only the external-anchor authority: OSF DOI is replaced by Zenodo DOI. All statistical criteria are unchanged.
- Superseded but retained read-only: v1.5, v1.6, v1.7. Their seals remain in `FREEZE_MANIFEST.jsonl`.

## Contents

| Path | Purpose |
|---|---|
| `ABLATION_CRITERIA_LOCKED*.json`, `*.sha256` | Frozen protocols v1.5/v1.6/v1.7/v1.8 and stable digests |
| `FREEZE_MANIFEST.jsonl` | Append-only, hash-chained ledger (seals, pending/resolved hashes, external anchors) |
| `DEVIATIONS.md` | Build-time deviations and pre-label audit errata |
| `OSF_PREREGISTRATION.md` | Historical v1.7 OSF text; no longer a gating precondition |
| `ZENODO_ANCHOR.md`, `ZENODO_V18_ANCHOR.md` | v1.7 and v1.8 Zenodo anchor summaries |
| `ZENODO_*_UPLOAD_STATE.json`, `ZENODO_*_METADATA.json` | Publication receipts and deposition metadata (no token stored) |
| `attest/` | Archived `--verify` outputs, preflight records, and Zenodo receipts |
| `build/`, `features/` | Build seals, provenance, Q4 diagnostic, and the unified support mask |
| `configs/` | #27 build config and sealed #20 fallback standby config |
| `tools/label_count_gate.py` | Separate label-count gate; synthetic self-test; no score output |
| `tools/make_v18.py` | Creates v1.8 from v1.7 under change control |
| `append_freeze_manifest.py` | Append-only ledger tool; verifies seal and chain |

## External anchors

- Private GitHub repository: `https://github.com/yeston463/forest-prereg`. Server-side `pushed_at` values are recorded as `PUSHED` records; client commit times are not used as anchors.
- Zenodo v1.7: DOI `10.5281/zenodo.24913390`, record `https://zenodo.org/records/24913390`, published `2026-12-07T03:10:02.485365+00:00`.
- Zenodo v1.8: DOI `10.5281/zenodo.24914584`, record `https://zenodo.org/records/24914584`, published `2026-12-07T04:07:37.186115+00:00`. Bundle SHA-256 `3946fe43674442cff9e08ad43039f71771b22f7b0fc519c95b4af7134dfcdd6e`; downloaded copy matches byte-for-byte.
- Each Zenodo ZIP contains a manifest snapshot ending before its own `EXTERNAL_ANCHOR` record so the deposited bytes remain immutable.

## Status at last anchor

- Build: 24/24 quarters sealed for #27; 73 rasters; support mask 23,064 rows / 19,819 passing.
- Labels: #27 lossyear totals read once for the gated fallback count only; no scores, spatial distribution, per-cell detail, or per-year breakdown were produced.
- Scoring: `scoring=NOT_PERFORMED`.
- Fallback count: passed on #27 (`subblock_years=2578`, `cell_years=247`, floor 150 for both); no fallback to #20. No scores were computed.
- Still pending hashes: `sample_list`, `operator_S_weights`.
- Earth Engine: Dynamic World and LandTrendr remain blocked by unregistered EE project; AEF uses GCS int8 COG and does not need EE.

## Verification

```bash
sha256sum -c ABLATION_CRITERIA_LOCKED_v1.8.sha256
python append_freeze_manifest.py --verify
python tools/label_count_gate.py --self-test
```

`--verify` recomputes every `prev_sha256`, so deletion or modification of any intermediate ledger record breaks the chain. A `PENDING` artifact is reported only if no later `RESOLVED` record exists.

## Discipline

After v1.8, no rule changes are permitted before label read, fallback count, and scoring, except to record a proven implementation error in a new protocol version. Mechanical hash additions and external anchors are allowed.
