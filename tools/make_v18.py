"""Create ABLATION_CRITERIA_LOCKED_v1.8.json (new file; v1.7 kept read-only).

Scope: replace OSF DOI with Zenodo DOI as the required external time anchor for
label count and scoring. Statistical criteria are unchanged. Trigger is a user
decision after the v1.7 Zenodo deposition was published, before any label read.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

REP = Path(r"C:\Users\赵航\Desktop\forest\data\reports_v2\ablation_freeze_20261206")
OLD = REP / "ABLATION_CRITERIA_LOCKED_v1.7.json"
NEW = REP / "ABLATION_CRITERIA_LOCKED_v1.8.json"
SIDECAR = REP / "ABLATION_CRITERIA_LOCKED_v1.8.sha256"
OLD_SEAL = "1a626bbf2bfe01bcfe28501a095a9a12a95ec8b161be04e8bd8a9f02e20b9b2e"
UTC = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
LOCAL = datetime.now().astimezone().isoformat(timespec="seconds")

d = json.loads(OLD.read_text(encoding="utf-8"))

d["schema"] = "ABLATION_CRITERIA_LOCKED/v1.8"
d["status"] = "LOCKED"
d["locked_utc"] = UTC
d["locked_local"] = LOCAL
d["sealed_before"] = [
    "任何目标区标签读取（lossyear 一次都未读）",
    "回退计数",
    "任何臂的拟合与打分",
    "v1.8 对应 Zenodo deposition 发布（新封条须先登记）",
]
d["sealed_after_build"] = dict(d.get("sealed_after_build", {}))
d["sealed_after_build"]["v17_file"] = "ABLATION_CRITERIA_LOCKED_v1.7.json"
d["sealed_after_build"]["v17_sha256"] = OLD_SEAL
d["sealed_after_build"]["why_legal_zh"] = (
    "v1.5、v1.6、v1.7 都在建图之后、标签读取之前发布。v1.8 只把外部时间锚点的权威从 OSF DOI "
    "替换为 Zenodo DOI，不改变任何统计判据、阈值、计数集合或判定词；发生在标签读取和回退计数之前。"
)
d["supersedes"] = {
    "file": "ABLATION_CRITERIA_LOCKED_v1.7.json",
    "schema": "ABLATION_CRITERIA_LOCKED/v1.7",
    "seal_sha256": OLD_SEAL,
    "status": "SUPERSEDED_PRE_LABEL_READ",
    "reason": "外部锚点权威从 OSF DOI 改为 Zenodo DOI；统计判据不变。",
}

# 1. The count gate now requires a Zenodo DOI anchor for v1.8, not OSF.
d["count_set"]["must_run_after"] = [
    "v1.8 封条",
    "v1.8 对应 Zenodo DOI 的 EXTERNAL_ANCHOR 入链",
]
d["count_set"]["anchor_authority"] = {
    "rule": "回退计数与任何 scoring 的外部时间锚点以 Zenodo DOI 为准，不再以 OSF DOI 为准。",
    "why": "用户明确要求把外部锚点改为 Zenodo；v1.7 的 Zenodo deposition 已发布但只锚定 v1.7，必须另发 v1.8 deposition。",
    "not_a_statistical_change": True,
}

# 2. Scoring hold follows the same authority.
d["scoring_hold"]["rule"] = (
    "任何 scoring 之前（含在已有区域上跑实验 A、任何探针/可视化/调参），必须先完成 git 私有远端推送，"
    "并完成 v1.8 对应 Zenodo deposition 发布与 DOI 入链。"
)
d["scoring_hold"]["verification"] = (
    "manifest 中须存在 PUSHED 与 ZENODO_PUBLISHED_V18 两条 EXTERNAL_ANCHOR 记录，否则 scoring 入口拒绝运行。"
)

# 3. External-anchor registry.
cc = d["change_control"]["append_only_manifest"]["external_anchors"]
cc["anchors"] = [
    {
        "id": "private_git",
        "action": "推送证据仓库到私有 GitHub 远端并读取服务器端 pushed_at",
        "note": "客户端时间不作锚点。",
    },
    {
        "id": "zenodo",
        "action": "发布 v1.8 证据包 Zenodo deposition，取得 DOI 并写入 EXTERNAL_ANCHOR",
        "note": "取代原 osf 锚点；OSF 文本仅作历史材料，不构成计数或 scoring 的前置条件。",
    },
]
cc["record_requirement"] = (
    "两项完成情况（提交哈希/服务器端推送时间、Zenodo DOI/记录 URL/服务器创建时间）追加进 manifest，"
    "作为 EXTERNAL_ANCHOR 记录。"
)

# 4. Revision log.
for r in d["revision_log"]:
    if r.get("id") == "ABL-08" and r.get("seal_sha256") == "COMPUTED_AFTER_THIS_REVISION":
        r["seal_sha256"] = OLD_SEAL
        r["note"] = "该哈希在 v1.7 封存后回填；此前为占位符。"

d["revision_log"].append({
    "id": "ABL-09",
    "utc": UTC,
    "change": (
        "外部时间锚点权威从 OSF DOI 改为 Zenodo DOI：count_set.must_run_after、scoring_hold 与 "
        "change_control.append_only_manifest.external_anchors 同步更新。统计判据、阈值、计数集合、"
        "敏感性版本、回退规则与三档判定均未改变。"
    ),
    "trigger": (
        "用户在 v1.7 的 Zenodo deposition 发布后明确要求『改成zenodo』。v1.7 仍要求 OSF DOI 入链，"
        "若直接沿用会构成读标签前的规则变更，因此以新文件 v1.8 发布。"
    ),
    "evidence": [
        "v1.7 governing seal = " + OLD_SEAL,
        "Zenodo v1.7 DOI 10.5281/zenodo.24913390 已于 2026-12-07T03:10:02.485365Z 发布，",
        "发布时 BUILD_SEAL.json 记录 labels_read=NONE、scoring=NOT_PERFORMED、lossyear_rasters_in_tree=0",
        "回退计数尚未运行；任何臂尚未拟合；sample_list 与 operator_S_weights 仍 PENDING",
        "v1.8 将另发 Zenodo deposition；旧 DOI 只锚定 v1.7，不用于锚定 v1.8",
    ],
    "why_not_result_driven": (
        "触发来源是外部锚点渠道的用户决定，不涉及任何召回、AUROC、η、正例计数或标签空间分布。"
        "改变发生在标签读取之前，且 v1.8 必须重新发布并取得自己的 Zenodo DOI 后才能计数。"
    ),
    "compliance": (
        "按 v1.7 change_control 以新文件发布，v1.7 只读保留且哈希未变；"
        "预注册条件改为 Zenodo DOI 后仍严格在标签读取前完成。"
    ),
    "seal_sha256": "COMPUTED_AFTER_THIS_REVISION",
    "status": "ACTIVE",
    "policy_note": "v1.8 之后直到读标签为止不再改任何规则；只允许机械执行、追加哈希与外部锚点。",
})

d["change_control"]["policy"] = (
    "v1.8 为最后一次规则修订。此后直到读标签、回退计数与任何打分完成，不再改任何规则；"
    "只允许机械执行、按 PENDING 追加哈希、追加外部锚点。任何进一步改动须新建 v1.9 并重新锚定。"
)
d["change_control"]["v18_note"] = (
    "v1.8 以新文件发布，v1.5 / v1.6 / v1.7 只读保留；哈希写在各自 sidecar 与 manifest 的 SEALED 记录里。"
)

text = json.dumps(d, ensure_ascii=False, indent=1) + "\n"
NEW.write_text(text, encoding="utf-8", newline="\n")
digest = hashlib.sha256(NEW.read_bytes()).hexdigest()
SIDECAR.write_text(f"{digest}  {NEW.name}\n", encoding="utf-8", newline="\n")
for r in d["revision_log"]:
    if r.get("id") == "ABL-09" and r.get("seal_sha256") == "COMPUTED_AFTER_THIS_REVISION":
        r["seal_sha256"] = digest
NEW.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
digest = hashlib.sha256(NEW.read_bytes()).hexdigest()
SIDECAR.write_text(f"{digest}  {NEW.name}\n", encoding="utf-8", newline="\n")

print(json.dumps({
    "file": NEW.name,
    "sha256": digest,
    "utc": UTC,
    "schema": d["schema"],
    "revision": d["revision_log"][-1]["id"],
    "count_set_must_run_after": d["count_set"]["must_run_after"],
    "scoring_hold_verification": d["scoring_hold"]["verification"],
}, ensure_ascii=False, indent=1))
