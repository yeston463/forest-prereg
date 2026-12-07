# OSF 预注册文本（可直接粘贴）

> 用途：给冻结文件加一层本机之外的时间戳。OSF 的登记时间由第三方记录，本机文件被改写也无法回溯修改 OSF 上的时间。
> 建议选 **OSF Preregistration**（不是 Registration 的 embargo 模式），提交后把 DOI 追加进 `FREEZE_MANIFEST.jsonl`。
>
> **提交前还有一个必须决定的事项**（见 `DEVIATIONS.md` N1）：冻结 v1.5 把 `loss_share` 的分母写成
> `valid_px`，而处女区 gx_virgin_22/23 的实现是 `(lossyear & canopy) / canopy_px`（冠层 `treecover2000 > 30`）。
> 两者给出的正例集合不同，会直接改变回退计数。请先决定「保持 v1.5」还是「与处女区对齐并新建 v1.6 协议」，
> 再提交 OSF——否则预注册会冻结一个尚未定死的标签定义。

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
| 链式清单 | `FREEZE_MANIFEST.jsonl`，只追加、每条含 `prev_sha256`；**以随本登记上传的附件为准**，其记录数与链头行哈希请从附件末行现场复核（清单在提交后仍会继续追加，故不在此固定序号）。冻结文件 sha256 稳定，不随清单追加变化 |
| 外部锚点 | 私有仓库 `https://github.com/yeston463/forest-prereg`（private=true）；服务器端推送时间见 manifest 的 `PUSHED` 记录（seq 13/14/16/24/28），均取自 `repos/yeston463/forest-prereg/activity`，不使用客户端提交时间 |
| 构建状态 | **已建图封存、未读标签、未打分**：24/24 季共 73 个栅格，0 场景读取失败；`support_mask` 23,064 行 / 19,819 通过，sha256 `dee0cbb12a5156b14cfb351b472e2d51a3ba423f9988a69acf93b9ba3c51802b`；`labels_read=NONE`、`scoring=NOT_PERFORMED`。建图期发现的两个退化季度已登记：2020Q1（0/961 格通过）、2022Q1（139/961，14.5%），均不放宽云量上限 |
| 回退计数集合（读标签前锁定，seq 25） | 只数目标年 **2020–2024**（2019 无 2018 参照、不可评分）；只数 `support_mask` 通过且 Q4 配对可用的行；子块 `loss_share ≥ 0.20`、格 `≥ 0.02`，**两者都须 ≥150** 才通过。计数只输出两个计数与 pass 布尔，不输出分数或空间明细 |
| 逐臂读取状态 | 4 个判定臂 READY：dNBR_F3 / I0_U / I0_S / AEF（AEF 走 GCS int8 COG，**不需要 Earth Engine**）；另 pooled_I0 / pooled_AEF 同路线；TemporalMAE 旧基线 READY。Dynamic World / LandTrendr = BLOCKED（Earth Engine 项目未注册） |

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
