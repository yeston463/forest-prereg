# forest-prereg — preregistration and evidence repository

Private repository. Protocols and audit evidence only: no raw imagery, no `lossyear` rasters, no model weights, no credentials, no score outputs, and no per-cell label detail.

## Governing protocol

- **Effective file:** `ABLATION_CRITERIA_LOCKED_v1.9.json`
- **SHA-256:** `9dbd1d7221d1d21e7832d2c4f953ab497661c7ff1efb89a6d159811ef0ff4691`
- v1.9 changes only the manual-interpretation sampling frame: unit 80 m subblock-year, 2x2 strata on
  F3 alarm (frozen source-domain threshold `0.08059430271387094`, shared by all regions) x Hansen
  label, per-frame quotas 80/80/80/150 over A/B/C/D, two frames (`frame_A` = gx_virgin_22 +
  gx_virgin_23, `frame_27`) sampled separately and never pooled, 780 samples, seed `20261206`.
  Statistical criteria (gate, eta, Holm, L0 operating point, label thresholds, fallback rule) are
  byte-identical to v1.8.
- v1.8 changed only the external-anchor authority: OSF DOI replaced by Zenodo DOI.
- Superseded but retained read-only: v1.5, v1.6, v1.7, v1.8. Their seals remain in `FREEZE_MANIFEST.jsonl`.

## Contents

| Path | Purpose |
|---|---|
| `ABLATION_CRITERIA_LOCKED*.json`, `*.sha256` | Frozen protocols v1.5/v1.6/v1.7/v1.8/v1.9 and stable digests |
| `FREEZE_MANIFEST.jsonl` | Append-only, hash-chained ledger (seals, pending/resolved hashes, external anchors) |
| `DEVIATIONS.md` | Build-time deviations (D1–D8) and pre-label audit errata |
| `OSF_PREREGISTRATION.md` | Historical v1.7 OSF text; no longer a gating precondition |
| `ZENODO_ANCHOR.md`, `ZENODO_V18_ANCHOR.md`, `ZENODO_V19_ANCHOR.md` | v1.7 / v1.8 / v1.9 Zenodo anchor summaries |
| `ZENODO_V19_README.md` | What the v1.9 bundle freezes and what it excludes |
| `ZENODO_*_UPLOAD_STATE.json`, `ZENODO_*_METADATA.json` | Publication receipts and deposition metadata (no token stored) |
| `attest/` | Archived `--verify` outputs, preflight records, and Zenodo receipts |
| `build/`, `features/` | Build seals, provenance, Q4 diagnostic, the unified support mask, the D8 corrected-feature build record and its aggregate comparison table |
| `configs/` | #27 build config and sealed #20 fallback standby config |
| `tools/label_count_gate.py` | Separate label-count gate; synthetic self-test; no score output |
| `tools/make_v18.py` | Creates v1.8 from v1.7 under change control |
| `append_freeze_manifest.py` | Append-only ledger tool; verifies seal and chain |

## External anchors

- Private GitHub repository: `https://github.com/yeston463/forest-prereg`. Server-side `pushed_at` values are recorded as `PUSHED` records; client commit times are not used as anchors.
- Zenodo v1.7: DOI `10.5281/zenodo.24913390`, record `https://zenodo.org/records/24913390`, published `2026-12-07T03:10:02.485365+00:00`.
- Zenodo v1.8: DOI `10.5281/zenodo.24914584`, record `https://zenodo.org/records/24914584`, published `2026-12-07T04:07:37.186115+00:00`. Bundle SHA-256 `3946fe43674442cff9e08ad43039f71771b22f7b0fc519c95b4af7134dfcdd6e`; downloaded copy matches byte-for-byte.
- Zenodo v1.9: DOI `10.5281/zenodo.24926471`, record `https://zenodo.org/records/24926471`, published `2026-12-07T10:08:39.461436+00:00`. Bundle SHA-256 `a734994d2bce326881137791714828057b2bc04400b3ae02621fc441a8a61db5` (469,806 bytes, 59 files); downloaded copy matches byte-for-byte.
- Each Zenodo ZIP contains a manifest snapshot ending before its own `EXTERNAL_ANCHOR` record so the deposited bytes remain immutable.

## Status at last anchor (v1.9)

- Build: 24/24 quarters sealed for #27; 73 rasters; support mask 23,064 rows / 19,819 passing.
- Labels: #27 Hansen labels read once (fallback count + scoring labels); all seven ablation arms scored and published after the v1.8 anchor.
- D8: the #27 F3 feature build was found to use the pre-correction `expand()`; both feature tables are retained, aggregate comparison recorded (`features/D8_FIXED_FEATURE_COMPARISON.json`, manifest seq 65). No threshold, gate, label definition, or criterion changed.
- Manual interpretation: v1.9 frame frozen and externally anchored; **no image exported, no reader has seen any image**. `sample_list` hash still pending and must be appended before any export.
- Still pending hashes: `sample_list`.
- Earth Engine: Dynamic World and LandTrendr remain blocked by unregistered EE project; AEF uses GCS int8 COG and does not need EE.

## Verification

```bash
sha256sum -c ABLATION_CRITERIA_LOCKED_v1.9.sha256
python append_freeze_manifest.py --verify
python tools/label_count_gate.py --self-test
```

`--verify` recomputes every `prev_sha256`, so deletion or modification of any intermediate ledger record breaks the chain. A `PENDING` artifact is reported only if no later `RESOLVED` record exists.

## Discipline

After v1.9, the manual-interpretation order is fixed: stratum totals → `sample_list` hash appended to the ledger → only then may any image be exported. No rule changes are permitted, except to record a proven implementation error in a new protocol version. Mechanical hash additions and external anchors are allowed.
