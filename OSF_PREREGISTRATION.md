# OSF 预注册文本（可直接粘贴）

> 用途：给冻结文件加一层本机之外的时间戳。OSF 的登记时间由第三方记录，本机文件被改写也无法回溯修改 OSF 上的时间。
> 建议选 **OSF Preregistration**（不是 Registration 的 embargo 模式），提交后把 DOI 追加进 `FREEZE_MANIFEST.jsonl`。

---

## 标题

Representation ablation for sub-canopy forest loss detection: pooling vs. representation bottleneck (frozen protocol)

## 描述

本预注册冻结一项表征消融实验的全部判据，冻结发生在目标区任何像素下载、任何标签读取、任何模型拟合之前。

**目标区**：广西候选点 #27（109.78310E, 25.71349N，20 km × 20 km）。选点规则为「到已用 4 区中心的最小球面距离」在 8 个过门候选中的序位（22 → 23 → 27 → 20 → …），#22/#23 已被前序实验消耗，故 #27 为序位第一的未消耗点。不采用按损失量挑点的方案。

**回退**：建图后、打分前统计两个正例计数（80 m 子块-年 ≥0.20 与 640 m 格-年 ≥0.02），两者均须 ≥150；任一不足即按同一序位顺延至 #20，只允许一次；#20 亦不足则终止并登记样本量不足。

**臂**：dNBR-F3（零拟合，仅作参照，η ≡ 1）、I0_U、I0_S、AEF_U、AEF_S、pooled_I0、pooled_AEF。U 为无符号距离，S 为开发域拟合的有向投影；S 仅在 4 个开发区的 train 分片拟合，评估区、处女区与 #27 不参与任何拟合。

**掩膜**：`valid_px ≥ 16` 且 `sub_canopy_share ≥ 0.50`，全部臂共用同一掩膜产物与同一行集；主分析在全部臂的公共支撑集上。

**标签**：80 m 子块正例 `loss_share ≥ 0.20`、640 m 格正例 `≥ 0.02`；模糊带在拟合中排除、评估中保留并计为负例。

**读出**：逻辑回归，`C = 0.5`、`class_weight = None`、`lbfgs`、`l2`、`max_iter = 2000`、`random_state = 20261206`，不做任何调参。

**工作点**：L0 阈值（源域负例 5% 分位）原样迁移，目标区不重标定；逐臂要求 `L0 FPR ≤ 0.10`。

**主描述量**：η = (R_unpool − R_pool)/(R_F3 − R_pool)，L0 阈值下的召回，640 m 格-年；按「表征 × 算子」四格分别判定，三档映射：η ≥ 0.70 且 CI 下界 ≥ 0.50 → 池化主瓶颈；0.30–0.70 → 共同瓶颈；η < 0.30 **且来自算子 S** → 表征在 80 m 层已丢失信号。U 单元不得落第三档；U 低而 S 不低时结论为「度量需要有向化」。

**分母下限**：`R_F3 − R_pool ≥ 0.15` 才报 η；0.05–0.15 仅进附表且须自助 CI 宽度 ≤ 0.30。

**多重比较**：Holm 仅用于 `ARM_VS_F3`（ΔR@5，双侧，按证据组分别校正，组内 m = 4）；三档判定不受 Holm 影响。

**参照产品**：Dynamic World trees 概率降幅替代 GLAD-S2，Q4 聚合锁定为中位数；Dynamic World 同为 Sentinel-2 光学逐景分类，不构成独立于光学的参照。

**人工判读**：分层 (区域 × 分数五分位)、seed 20261206、样本清单哈希先于任何图集导出落盘、图集隐去层信息并随机打乱、双人盲判、Cohen's κ ≥ 0.60。

## 冻结标识

| 项 | 值 |
|---|---|
| 协议 | `ABLATION_TRANSFER_20261206` / schema v1.5 |
| 冻结文件 sha256 | `d8b75018f74d5107193bfe357311f3054dce5967a50bf8faf81e28fd3c16066a` |
| 冻结时刻（UTC，manifest seq 11） | 2026-12-06T14:04:51Z |
| manifest 记录数 / 链式头 | 16 条 / seq 16（每条的 `prev_sha256` 指向前一条原始行） |
| 链头行 sha256 | `18ee81b03adbc89c5d34cec9b089b892346b433f21f6795244185e73ae5cabff` |
| manifest 全文件 sha256（截至 seq 16） | `da4c594b7348ed6a27c5bb728de6f4eeca54c0871bbc8a78dc4a9eea6c1ec885` |
| 外部锚点 | 私有仓库 `https://github.com/yeston463/forest-prereg`（private=true）；服务器端推送时间 2026-12-06T14:08:29Z（seq 13）、14:08:53Z（seq 14）、14:15:31Z（seq 15）、14:15:45Z（seq 16），均取自 `repos/yeston463/forest-prereg/activity`，不使用客户端提交时间 |
| 构建状态 | 未构建：0 像元、0 合成、0 标签读取、0 拟合、0 次 S 拟合。建图前预检已完成（`attest/PREFLIGHT_27_20261206T141345Z.json`，seq 15）：Sentinel-2 STAC 路线 2019–2024 六年齐备，Earth Engine 因 Cloud 项目未注册而不可用，Dynamic World / AEF / LandTrendr 三臂尚未读取 |

> 说明：manifest 为只追加结构，其**全文件**哈希会随后续记录变化，故同时给出「记录数 + 链头行哈希」作为可复核的定位；冻结文件的 sha256 不变。

## 后续变更政策

本协议为最后一轮规则修订。此后不接受规则层面的改动；只允许 (a) 按回退规则机械顺延候选点，(b) 把 `support_mask`、`sample_list`、`operator_S_weights` 的哈希以追加方式写入 manifest。任何规则改动须新建协议并重新预注册。

---

## 操作步骤

1. osf.io → 新建项目 → Registrations → New registration → Preregistration。
2. 粘贴上文；上传 `ABLATION_CRITERIA_LOCKED.json` 与 `FREEZE_MANIFEST.jsonl` 作为附件。
3. 提交后记录 DOI，然后（**用 `--event`，不要用 `--artifact`**；后者要求先有 PENDING 记录，会被拒绝）：

```bash
cd data/reports_v2/ablation_freeze_20261206
python append_freeze_manifest.py --event \
  --artifact EXTERNAL_ANCHOR --status OSF_REGISTERED \
  --path "osf:10.17605/OSF.IO/XXXXX" --sha256 <DOI 页面显示的注册版本哈希> \
  --note "OSF 预注册完成，DOI=10.17605/OSF.IO/XXXXX；注册时刻 <页面时间>。至此 scoring_hold 的 git 与 OSF 两个条件均满足。"
```

4. 追加后重新 `--verify`，并把 `FREEZE_MANIFEST.jsonl` 与 `OSF_PREREGISTRATION.md` 同步到 `data/prereg_stage/forest-prereg/` 后推送，让该条记录也进入外部锚点。
