"""Create ABLATION_CRITERIA_LOCKED_v1.7.json (new file; v1.6 kept read-only).

Three pre-label-read corrections requested by the user:
  1. the sensitivity gate must FULLY reproduce the virgin cell gate (canopy >30 & <255,
     canopy_px/4096 >= 0.30), not merely lower 0.50 to 0.30; a second "threshold-only"
     variant is pre-specified separately.
  2. the fallback count uses the MAIN gate only; sensitivity counts never participate.
  3. revision_log records the trigger evidence: item-by-item code/protocol audit, not
     results; labels_read NONE; all 24 guard blocks are synthetic probe paths.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

REP = Path(r"C:\Users\赵航\Desktop\forest\data\reports_v2\ablation_freeze_20261206")
OLD = REP / "ABLATION_CRITERIA_LOCKED_v1.6.json"
NEW = REP / "ABLATION_CRITERIA_LOCKED_v1.7.json"
SIDECAR = REP / "ABLATION_CRITERIA_LOCKED_v1.7.sha256"
OLD_SEAL = "c1ed0aa0390ffb8ad527ee4fd0390f3577cc71f2deff1553c55b39dc0b6580da"
UTC = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
LOCAL = datetime.now().astimezone().isoformat(timespec="seconds")

d = json.loads(OLD.read_text(encoding="utf-8"))

d["schema"] = "ABLATION_CRITERIA_LOCKED/v1.7"
d["status"] = "LOCKED"
d["locked_utc"] = UTC
d["locked_local"] = LOCAL
d["sealed_before"] = [
    "任何目标区标签读取（lossyear 一次都未读）",
    "回退计数",
    "任何臂的拟合与打分",
    "OSF 预注册（新封条须先登记）",
]
d["sealed_after_build"] = dict(d.get("sealed_after_build", {}))
d["sealed_after_build"]["v16_file"] = "ABLATION_CRITERIA_LOCKED_v1.6.json"
d["sealed_after_build"]["v16_sha256"] = OLD_SEAL
d["sealed_after_build"]["why_legal_zh"] = (
    "v1.5、v1.6 都在建图之后仍在标签读取之前发布。v1.7 修正的是 v1.6 里 sensibility 门"
    "定义的漏写与回退计数归属的潜在歧义——两者都属于读标签前必须消除的研究者自由度，"
    "不是根据结果调整判据。v1.6 只读保留。"
)
d["supersedes"] = {
    "file": "ABLATION_CRITERIA_LOCKED_v1.6.json",
    "schema": "ABLATION_CRITERIA_LOCKED/v1.6",
    "seal_sha256": OLD_SEAL,
    "status": "SUPERSEDED_PRE_LABEL_READ",
    "reason": "敏感性门需完整复现处女区格级门；回退计数归属需明确只依主门。",
}

# ---------------------------------------------------------------- 1. two pre-specified sensitivities
cc = d["mask_contract"]["cross_region_comparability"]
cc["pre_specified_sensitivity"] = {
    "status": "PRE_SPECIFIED_BEFORE_LABEL_READ",
    "count": 2,
    "variants": [
        {
            "id": "S1_FULL_VIRGIN_GATE",
            "label_zh": "完整复现处女区格级门（与处女区同门）",
            "definition": (
                "canopy = (treecover2000 > 30) 且 < 255；canopy_share = canopy_px / 4096；"
                "通过条件 canopy_share >= 0.30 且 yoy_evaluable（Q4 配对 share >= 0.25）。"
                "不使用主门的 valid_px>=16，也不使用 sub_canopy_share>=0.50。"
            ),
            "code_reference": (
                "gx_virgin_22/23: sup_yoy = (canopy_share >= 0.30) & yoy_evaluable；"
                "03_build_features_FIXED.py:42 CANOPY_MIN=30、:186 canopy_share、"
                "01_freeze_protocol.py:196"
            ),
            "may_be_described_as_same_gate_as_virgin": True,
        },
        {
            "id": "S2_THRESHOLD_ONLY",
            "label_zh": "只把占比阈值 0.50 降到 0.30，冠层定义不变",
            "definition": (
                "保留主门结构 valid_px >= 16 且 sub_canopy_share >= 0.30，"
                "冠层仍为 treecover2000 >= 50、分母仍为 valid_px。"
            ),
            "may_be_described_as_same_gate_as_virgin": False,
            "why_present": "用于分离『阈值变化』与『冠层定义变化』各自贡献；不得称为与处女区同门。",
        },
    ],
    "common_rules": [
        "两者都只作敏感性报告，不改主表、不改判定词、不改回退决定",
        "结果表须逐列标明所用的支撑门（S1 / S2 / 主门），不得省略",
        "不得在看到结果后新增第三种门或改选其中一种作为主分析",
    ],
}
cc["must_state_in_methods"] = (
    "#27 主门（valid_px>=16 且 sub_canopy_share>=0.50，冠层>=50）与处女区格级门有意不同；"
    "S1 才完整复现处女区门，S2 只改占比。两者均预注册，均不改变主分析。"
)

# ---------------------------------------------------------------- 2. fallback uses main gate only
d["count_set"]["gate_authority"] = {
    "rule": "回退计数只依据主分析门（valid_px>=16 且 sub_canopy_share>=0.50，冠层>=50）计算。",
    "rule_zh": (
        "S1 / S2 敏感性门的计数不参与回退决定，也不得作为回退与否的备选路径。"
        "禁止出现『主门计数不足但敏感性门足够于是改用敏感性门』的事后选择。"
    ),
    "sensitivity_counts_policy": "若报告敏感性门计数，只能作为诊断列，且必须同时报告主门计数与最终采用的门。",
}
d["fallback_rule"]["positive_counts"]["gate_authority_ref"] = "count_set.gate_authority（本文件，v1.7 新增）"
d["fallback_rule"]["no_path_selection_after_results"] = True

# ---------------------------------------------------------------- 3. revision log evidence
for r in d["revision_log"]:
    if r.get("id") == "ABL-07" and r.get("seal_sha256") == "COMPUTED_AFTER_THIS_REVISION":
        r["seal_sha256"] = OLD_SEAL
        r["note"] = "该哈希在 v1.6 封存后回填；此前为占位符。"

d["revision_log"].append({
    "id": "ABL-08",
    "utc": UTC,
    "change": (
        "(1) 敏感性门拆成两个预先写死的版本：S1 完整复现处女区格级门"
        "（冠层 >30 & <255、canopy_px/4096 >= 0.30、yoy_evaluable），S2 只把占比 0.50 改为 0.30"
        "而冠层定义不变；只有 S1 可称为与处女区同门。"
        "(2) 明确规定回退计数只依据主门 0.50，敏感性门计数不参与决定、不得事后选路径。"
        "(3) 在本条登记触发原因与证据。"
    ),
    "trigger": (
        "用户逐项比对 v1.6 的敏感性措辞与处女区实现后发现：v1.6 只写『用 0.30 重算』，"
        "未同步改冠层定义（主门 >=50 vs 处女区 >30）与分母（valid_px vs 4096），"
        "因此按原措辞做出的敏感性并不等于处女区门，却可能在文中被称为同门。"
    ),
    "evidence": [
        "逐项核对：ABLATION_CRITERIA_LOCKED_v1.6.json（mask_contract / label_definition）"
        "对 data/scratch/bitemporal_external_20261206/03_build_features_FIXED.py:42/186/202/303 "
        "与 01_freeze_protocol.py:147/196、POST_UNBLIND_OBSERVATIONS.md:61",
        "核对时 labels_read = NONE；build/BUILD_SEAL.json 记录 scoring=NOT_PERFORMED、"
        "lossyear_rasters_in_tree=0",
        "build/_guard_attempts.jsonl 的 24 条拦截全部为合成探针路径"
        "（nonexistent/、anything/、x/、probe/），无一条指向真实 lossyear 路径",
        "回退计数尚未运行，OSF 尚未提交，任何臂尚未拟合；本次修订不接触任何结果侧信息",
    ],
    "why_not_result_driven": (
        "触发来源是代码与协议的逐项一致性核对，不是任何召回、AUROC、η 或正例计数。"
        "核对发生在标签读取之前，因此不存在看到结果后调整判据的可能。"
    ),
    "compliance": (
        "按 v1.6 change_control 以新文件发布，v1.6 只读保留且哈希未变；"
        "仍属预注册阶段（未读标签、未计数、未拟合、未提交 OSF）。"
    ),
    "seal_sha256": "COMPUTED_AFTER_THIS_REVISION",
    "status": "ACTIVE",
    "policy_note": "v1.7 之后直到读标签为止不再改任何规则；只允许机械执行、追加哈希与外部锚点。",
})

d["change_control"]["policy"] = (
    "v1.7 为最后一次规则修订。此后直到读标签、回退计数与任何打分完成，不再改任何规则；"
    "只允许机械执行、按 PENDING 追加哈希、追加外部锚点。任何进一步改动须新建 v1.8 并重新预注册。"
)
d["change_control"]["v17_note"] = (
    "v1.7 以新文件发布，v1.5 / v1.6 只读保留；哈希写在各自 sidecar 与 manifest 的 SEALED 记录里。"
)

text = json.dumps(d, ensure_ascii=False, indent=1) + "\n"
NEW.write_text(text, encoding="utf-8", newline="\n")
digest = hashlib.sha256(NEW.read_bytes()).hexdigest()
SIDECAR.write_text(f"{digest}  {NEW.name}\n", encoding="utf-8", newline="\n")
print(json.dumps({
    "file": NEW.name, "sha256": digest, "utc": UTC,
    "schema": d["schema"], "revision": d["revision_log"][-1]["id"],
    "sensitivity_variants": [v["id"] for v in cc["pre_specified_sensitivity"]["variants"]],
    "gate_authority": d["count_set"]["gate_authority"]["rule"],
}, ensure_ascii=False, indent=1))
