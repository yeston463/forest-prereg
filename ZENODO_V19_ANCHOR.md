# Zenodo v1.9 external anchor

- DOI: `10.5281/zenodo.24926471`
- Record: `https://zenodo.org/records/24926471`
- Manifest record: seq `67`, status `EXTERNAL_ANCHOR`
- Governing protocol: `ABLATION_CRITERIA_LOCKED_v1.9.json` / `9dbd1d7221d1d21e7832d2c4f953ab497661c7ff1efb89a6d159811ef0ff4691`
- Bundle ZIP: `ablation_prereg_v1.9_zenodo.zip`, SHA-256 `a734994d2bce326881137791714828057b2bc04400b3ae02621fc441a8a61db5`, 469,806 bytes, 59 files
- Server creation time: `2026-12-07T10:08:39.461436+00:00`
- Verification: downloaded copy SHA-256 matches the local bundle byte-for-byte; server-side checksum `md5:fd05addee6ee105995c90e5b9759edc5` matches the local MD5
- Manifest snapshot inside the deposited bundle: seq `66` (`9f671e275b5800be0b4755b29c507fc761f6e9ff8aaf2f4ac35499f1c573efa5`)

v1.9 changes only the manual-interpretation sampling frame: unit 80 m subblock-year, 2x2 strata on
F3 alarm (frozen source-domain threshold `0.08059430271387094`, shared by all regions) x Hansen
label, per-frame quotas 80/80/80/150, frame_A (gx_virgin_22 + gx_virgin_23) and frame_27 sampled
separately and never pooled, 780 samples, seed 20261206. All statistical criteria are identical to
v1.8. The deposited description also states the frame's 80 m native eligibility gates (finite
`s_F3_sub`, `valid_px >= 16`, `canopy_px_sub >= 32`, `(0, 0.20)` excluded) and the D8
implementation-alignment status.

At anchor time: the #27 Hansen labels had already been read and all seven ablation arms had already
been scored (after the v1.8 anchor); **no manual-interpretation image had been exported and no
reader had seen any image**. This anchor exists to fix the frame before any image is shown. The
`sample_list` hash is appended to the ledger after this anchor and before any export.
