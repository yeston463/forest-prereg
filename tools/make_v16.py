"""Create ABLATION_CRITERIA_LOCKED_v1.6.json as a NEW file.

v1.5's own change_control says: "首次构建之后，任何改动一律新建文件
（ABLATION_CRITERIA_LOCKED_v2.json），原文件只读保留。"  This script honours that: v1.5 is
never touched, and v1.6 is a full standalone protocol.

v1.6 is one atomic pre-label-read revision containing:
  1. loss_share denominator aligned to the virgin implementation:
     (lossyear & canopy>30) / canopy_px, at BOTH 80 m and 640 m levels.
  2. the 0.50 support gate is KEPT as an intentional #27-vs-virgin difference and a 0.30
     sensitivity is PRE-SPECIFIED (not to be added after seeing results).
  3. canopy thresholds are assigned explicitly to their jurisdictions.
  4. the seq-25 counting set is moved into the protocol itself.
  5. N2 (window_stride=2, TemporalMAE not among the 7 arms) is moved into the protocol.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

REP = Path(r"C:\Users\赵航\Desktop\forest\data\reports_v2\ablation_freeze_20261206")
OLD = REP / "ABLATION_CRITERIA_LOCKED.json"
NEW = REP / "ABLATION_CRITERIA_LOCKED_v1.6.json"
SIDECAR = REP / "ABLATION_CRITERIA_LOCKED_v1.6.sha256"
OLD_SEAL = "d8b75018f74d5107193bfe357311f3054dce5967a50bf8faf81e28fd3c16066a"
UTC = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
LOCAL = datetime.now().astimezone().isoformat(timespec="seconds")

d = json.loads(OLD.read_text(encoding="utf-8"))

# ---------------------------------------------------------------- metadata
d["schema"] = "ABLATION_CRITERIA_LOCKED/v1.6"
d["status"] = "LOCKED"
d["locked_utc"] = UTC
d["locked_local"] = LOCAL
d["sealed_before"] = [
    "任何目标区标签读取（lossyear 一次都未读）",
    "任何臂的拟合与打分",
    "回退计数（本版必须先于回退计数生效）",
    "OSF 预注册（新封条须先登记，再计数）",
]
d["sealed_after_build"] = {
    "value": True,
    "why_legal_zh": (
        "v1.5 在任何构建之前封存。v1.6 发生在建图与封存之后，但仍在标签读取、回退计数与任何打分之前。"
        "它修正的是两个在建图核对中暴露的、会改变正例集合与支撑集的实质定义错误，"
        "不是根据结果调整判据；且按 v1.5 自身的 change_control 规定以新文件形式发布，v1.5 只读保留。"
    ),
    "v15_file": "ABLATION_CRITERIA_LOCKED.json",
    "v15_sha256": OLD_SEAL,
}
d["supersedes"] = {
    "file": "ABLATION_CRITERIA_LOCKED.json",
    "schema": "ABLATION_CRITERIA_LOCKED/v1.5",
    "seal_sha256": OLD_SEAL,
    "status": "SUPERSEDED_PRE_LABEL_READ",
    "reason": "建图后核对发现 loss_share 分母与支撑门与处女区实现不一致；在读取任何标签之前一次性修正。",
}

# close the placeholder left by ABL-06
for r in d["revision_log"]:
    if r.get("id") == "ABL-06" and r.get("seal_sha256") == "COMPUTED_AFTER_THIS_REVISION":
        r["seal_sha256"] = OLD_SEAL
        r["note"] = "该哈希在封存后回填；此前为占位符。"

d["revision_log"].append({
    "id": "ABL-07",
    "utc": UTC,
    "change": (
        "一次性修订五项：(1) loss_share 分母由 valid_px 改为 (lossyear & canopy>30)/canopy_px，"
        "80 m 子块与 640 m 格两层同时对齐处女区实现；(2) 支撑门 0.50 保留为 #27 与处女区的"
        "有意差异，并预先规定用 0.30 重算的敏感性分析；(3) 明确 canopy>=50 只管辖支撑门的"
        "sub_canopy_share，canopy>30 管辖 F3 分母、loss_share 与 Q4 配对可用判据；"
        "(4) 把 seq25 的回退计数集合并入文件本体；(5) 把 N2（window_stride=2、TemporalMAE 不在"
        "7 个判定臂内）并入文件本体。"
    ),
    "why": (
        "处女区 gx_virgin_22/23 的实现用 (lossyear & canopy)/canopy_px（CANOPY_MIN=30），"
        "而 v1.5 写的是 损失像元/valid_px；两者正例集合不同，会直接改变回退计数。"
        "支撑门同样不一致：处女区格级为 canopy_share>=0.30（canopy>30 / 4096），"
        "v1.5 为 sub_canopy_share>=0.50（canopy>=50 / valid_px）加 valid_px>=16。"
        "两者都在读标签之前发现，修正在计数之前完成，不涉及任何结果。"
    ),
    "compliance": (
        "建图已完成并封存（73 个栅格，labels_read=NONE、scoring=NOT_PERFORMED），"
        "但 lossyear 一次都未读、回退计数未运行、任何臂未拟合、OSF 未提交。"
        "按 v1.5 change_control 以新文件发布，原文件只读保留。"
    ),
    "seal_sha256": "COMPUTED_AFTER_THIS_REVISION",
    "status": "ACTIVE",
    "policy_note": "v1.6 之后直到读标签为止不再改任何规则；只允许机械执行、追加哈希与外部锚点。",
})

# ---------------------------------------------------------------- 1. loss_share denominators
for unit in d["label_definition"]["units"].values():
    unit["loss_share_definition"] = (
        "该单元在该目标年内被 Hansen lossyear 标为损失且位于冠层掩膜内的像元数 / "
        "该单元的冠层像元数 canopy_px；冠层掩膜为 treecover2000 > 30 且 < 255。"
        "与 gx_virgin_22/23 的实现逐字一致（03_build_features_FIXED.py:202/303 与 :342）。"
    )
d["label_definition"]["canopy_rule"] = {
    "mask": "treecover2000 > 30 and < 255",
    "reference": "gx_virgin_22/23, CANOPY_MIN=30 in 03_build_features_FIXED.py:42",
    "applies_to": ["subblock_80m loss_share", "cell_640m loss_share", "F3 canopy_px",
                   "T_pair_yoy Q4-pair share"],
}
d["label_definition"]["aligned_with_virgin"] = True

# ---------------------------------------------------------------- 2/3. mask contract + canopy jurisdictions
d["mask_contract"]["gates"]["sub_canopy_share_min"] = 0.50
d["mask_contract"]["gates"]["valid_px_min"] = 16
d["mask_contract"]["canopy_jurisdiction"] = {
    "treecover_ge_50": {
        "governs": "support_mask.sub_canopy_share 的分子（冠层像元定义）",
        "denominator": "valid_px",
        "threshold": 0.50,
        "note_zh": "只决定哪些 640 m 格进入支撑集；不参与 F3 统计量与 loss_share。",
    },
    "treecover_gt_30_lt_255": {
        "governs": ["F3 的 canopy_px 分母", "loss_share 的分子与分母",
                    "T_pair_yoy 的 Q4 配对可用判据（canopy∩valid / canopy_px >= 0.25）"],
        "note_zh": "与 gx_virgin_22/23 完全一致，是保证 #27 与处女区在同一统计量上可比的定义。",
    },
    "do_not_merge": "两个冠层阈值服务于不同量，不得在方法里笼统写成一个『冠层定义』。",
}
d["mask_contract"]["cross_region_comparability"] = {
    "intentional_difference": True,
    "virgin_cell_gate": "canopy_share >= 0.30，canopy = treecover2000 > 30，分母 4096（整格）",
    "v16_cell_gate": "valid_px >= 16 且 sub_canopy_share >= 0.50，canopy = treecover2000 >= 50，分母 valid_px",
    "why_kept": (
        "0.50 + valid_px>=16 是冻结 v1.5 起就写死、并在最初需求中明确要求全部 7 臂共用的门；"
        "处女区也在 80 m 子块层使用 SUB_CANOPY_MIN=0.50 与 valid_px>=16，"
        "故 0.50 本身不是外来阈值，差别在于它作用的层级与冠层定义。"
        "#27 的该门通过率为 92.8%–95.4%（退化季度除外），不构成过度筛选。"
    ),
    "must_state_in_methods": (
        "#27 与 gx_virgin_22/23 的格级支撑门有意不同；两区结果按证据组分别报告，不合并成单一数字。"
    ),
    "pre_specified_sensitivity": {
        "status": "PRE_SPECIFIED_BEFORE_LABEL_READ",
        "rule": "用处女区的格级门 canopy_share >= 0.30（canopy>30 / 4096）重算全部结果与 η 三档落位",
        "use": "只作敏感性报告，不改主表、不改判定词、不改回退决定",
        "must_not_be_added_after_results": True,
    },
}

# ---------------------------------------------------------------- 4. counting set in the file itself
d["count_set"] = {
    "status": "LOCKED_BEFORE_LABEL_READ",
    "manifest_record": "FREEZE_MANIFEST.jsonl seq 25 (LOCKED_BEFORE_LABEL_READ)",
    "years": [2020, 2021, 2022, 2023, 2024],
    "exclude_2019_why": "2019 需要 2018 参照，2018 不在冻结的 24 季窗口内，T_pair_yoy 不可达。",
    "row_policy": (
        "只数 support_mask 通过（valid_px>=16 且 sub_canopy_share>=0.50）且 Q4 配对可用的行。"
        "参照取 {Y-1}Q4（逐格回退 {Y-1}Q3），目标取 {Y}Q4，按 canopy∩valid / canopy_px >= 0.25 判定。"
        "2022 年只取决于 2021Q4 与 2022Q4，2022Q1 不参与。"
    ),
    "counters": [
        {"id": "subblock_years", "unit": "80 m 子块-年", "threshold": 0.20, "floor": 150},
        {"id": "cell_years", "unit": "640 m 格-年", "threshold": 0.02, "floor": 150},
    ],
    "logical_form": "PASS = (subblock_years >= 150) AND (cell_years >= 150)",
    "output_policy": "只输出 subblock_years / cell_years / pass_boolean，禁止分数、空间分布、逐格明细。",
    "frozen_artifact": "features/support_mask.parquet",
    "frozen_artifact_sha256": "dee0cbb12a5156b14cfb351b472e2d51a3ba423f9988a69acf93b9ba3c51802b",
    "must_run_after": ["v1.6 封条", "OSF DOI 的 EXTERNAL_ANCHOR 入链"],
    "if_fail": "按 ordering_frozen 顺延 #20（STANDBY 配置已备），只允许一次；#20 也不足则 ABORT。",
}
d["fallback_rule"]["positive_counts"]["count_set_ref"] = "count_set（本文件，v1.6 新增）"

# ---------------------------------------------------------------- 5. N2 in the file
d["build_scope"]["window_grid"] = {
    "window_t": 8,
    "window_stride": 2,
    "n_windows_24_quarters": 9,
    "why_stride_2": (
        "冻结文件未固定该参数；本项目每一个已建成的开发区 patch 集实测都是 stride 2。"
        "取 2 使旧滑窗基线的窗口密度与开发区可比。该选择发生在任何打分之前。"
    ),
}
d["build_scope"]["arms_scope"] = {
    "verdict_arms": ["dNBR_F3", "I0_U", "I0_S", "AEF_U", "AEF_S", "pooled_I0", "pooled_AEF"],
    "temporalmae_status": "旧滑窗基线，不在 7 个判定臂之内",
    "affected_by_window_grid": ["TemporalMAE only"],
    "not_affected": [
        "主读出 T_pair_yoy（只用 Q4 配对）",
        "I0_U / I0_S / pooled_I0（单期独立前向，{Y-1}Q4 与 {Y}Q4 两个 token）",
        "AEF 各臂（年度嵌入）",
    ],
}
d["build_scope"]["degraded_quarters"] = {
    "2020Q1": {"cells_passing": "0/961", "cause": "冻结 65% 云量上限下无合格景"},
    "2022Q1": {"cells_passing": "139/961 (14.5%)", "cause": "单景、AOI 云量 93.9%"},
    "policy": "保留季度、不放宽上限；7 个判定臂只用 Q4 配对，均不受影响。",
}

# ---------------------------------------------------------------- discipline
d["change_control"]["policy"] = (
    "v1.6 为最后一次规则修订。此后直到读标签、回退计数与任何打分完成，不再改任何规则；"
    "只允许机械执行、按 PENDING 追加哈希、追加外部锚点。任何进一步改动须新建 v1.7 并重新预注册。"
)
d["change_control"]["v16_note"] = (
    "v1.6 以新文件发布，v1.5 只读保留；冻结文件哈希写在 ABLATION_CRITERIA_LOCKED_v1.6.sha256 "
    "与 manifest 的 SEALED 记录里。"
)

# ---------------------------------------------------------------- write + seal
text = json.dumps(d, ensure_ascii=False, indent=1) + "\n"
NEW.write_text(text, encoding="utf-8", newline="\n")
digest = hashlib.sha256(NEW.read_bytes()).hexdigest()
SIDECAR.write_text(f"{digest}  {NEW.name}\n", encoding="utf-8", newline="\n")
print(json.dumps({
    "file": NEW.name, "sha256": digest, "utc": UTC,
    "schema": d["schema"], "revision": d["revision_log"][-1]["id"],
    "loss_share_definition": d["label_definition"]["units"]["cell_640m"]["loss_share_definition"][:110],
    "count_years": d["count_set"]["years"],
    "window_stride": d["build_scope"]["window_grid"]["window_stride"],
}, ensure_ascii=False, indent=1))
