# OSF 预注册文本（可直接粘贴）

> 用途：给冻结文件加一层本机之外的时间戳。OSF 的登记时间由第三方记录，本机文件被改写也无法回溯修改 OSF 上的时间。
> 建议选 **OSF Preregistration**（不是 Registration 的 embargo 模式），提交后把 DOI 追加进 `FREEZE_MANIFEST.jsonl`。
>
> 本稿只引用**冻结文件的哈希**（稳定）与证据仓库地址，**不引用链头序号或提交哈希**——
> 这两者会随每次追加/提交变化，写进正文会造成自引用。提交哈希与服务器端推送时间已逐条记在
> `FREEZE_MANIFEST.jsonl` 的 `PUSHED` 记录里，随附件一并上传即可复核。

---

## 标题

Representation ablation for sub-canopy forest loss detection: pooling vs. representation bottleneck (frozen protocol v1.7)

## 描述

本预注册冻结一项表征消融实验的全部判据。v1.5 于建图之前冻结；v1.6 与 v1.7 均在建图封存之后、**任何标签读取、回退计数与拟合打分之前**发布：v1.6 修正两处与处女区不一致的定义，v1.7 进一步把敏感性门写死为两个版本并明确回退计数归属。各版均按前版自身的变更控制以新文件发布，旧版只读保留。

**目标区**：广西候选点 #27（109.78310E, 25.71349N，20 km × 20 km）。选点规则为「到已用 4 区中心的最小球面距离」在 8 个过门候选中的序位（22 → 23 → 27 → 20 → …），#22/#23 已被前序实验消耗，故 #27 为序位第一的未消耗点。不采用按损失量挑点的方案。

**回退**：建图后、打分前统计两个正例计数（80 m 子块-年 ≥0.20 与 640 m 格-年 ≥0.02），两者均须 ≥150；任一不足即按同一序位顺延至 #20，只允许一次；#20 亦不足则终止并登记样本量不足。若回退发生，须如实写明 #27 的标签总量已被读取，#20 不得称为从未碰过的点。

**回退计数集合（v1.6 已写入文件本体）**：只数目标年 2020–2024（2019 缺 2018 参照，不可评分）；只数 `support_mask` 通过且 Q4 配对可用的行；两个计数都 ≥150 才通过。**回退只依据主门（0.50）计算；敏感性门的计数不参与决定，禁止事后选路径。**计数只输出两个计数与 pass 布尔，不输出分数、空间分布或逐格明细。

**臂**：dNBR-F3（零拟合，仅作参照，η ≡ 1）、I0_U、I0_S、AEF_U、AEF_S、pooled_I0、pooled_AEF，共 7 个判定臂。U 为无符号距离，S 为开发域拟合的有向投影；S 仅在 4 个开发区的 train 分片拟合，评估区、处女区与 #27 不参与任何拟合。TemporalMAE 为旧滑窗基线，不在 7 臂之内。

**窗口网格**：`window_t = 8`、`window_stride = 2`（24 季共 9 窗口）。冻结文件未固定该参数；取 2 是为了使 TemporalMAE 与全部已建成开发区基线窗口密度一致。I0_U / I0_S / pooled_I0 走单期独立前向（两个 Q4 token），AEF 走年度嵌入，均不受影响。

**掩膜**：`valid_px ≥ 16` 且 `sub_canopy_share ≥ 0.50`（冠层 `treecover2000 ≥ 50`，分母 `valid_px`），全部 7 臂共用同一掩膜产物与同一行集。这与处女区格级门 `canopy_share ≥ 0.30`（冠层 `>30`，分母 4096）是**有意差异**：两区结果按证据组分别报告，不合并。已预先规定两个敏感性版本：**S1** 完整复现处女区格级门（冠层 `>30 且 <255`、`canopy_px/4096 ≥ 0.30`、`yoy_evaluable`，不使用主门的 `valid_px≥16` 与 `sub_canopy_share≥0.50`），**只有 S1 可称为与处女区同门**；**S2** 只把占比阈值 0.50 改为 0.30，冠层仍 `≥50`、分母仍 `valid_px`，不得称为同门。两者都只作敏感性，不改主表与判定词，结果表须标明所用门，不得事后新增或改选。

**标签**：80 m 子块正例 `loss_share ≥ 0.20`、640 m 格正例 `≥ 0.02`。两层 `loss_share` 均定义为 `(lossyear & canopy>30) / canopy_px`，冠层掩膜为 `treecover2000 > 30 且 < 255`，与 gx_virgin_22/23 的实现一致。模糊带在拟合中排除、评估中保留并计为负例。

**冠层阈值管辖**：`≥50` 只管支撑门 `sub_canopy_share` 的分子；`>30` 管 F3 的 `canopy_px`、`loss_share` 的分子分母、以及 Q4 配对可用判据。两者不得混写成一个冠层定义。

**读出**：逻辑回归，`C = 0.5`、`class_weight = None`、`lbfgs`、`l2`、`max_iter = 2000`、`random_state = 20261206`，不做任何调参。

**工作点**：L0 阈值（源域负例 5% 分位）原样迁移，目标区不重标定；逐臂要求 `L0 FPR ≤ 0.10`。

**主描述量**：η = (R_unpool − R_pool)/(R_F3 − R_pool)，L0 阈值下的召回，640 m 格-年；按「表征 × 算子」四格分别判定，三档映射：η ≥ 0.70 且 CI 下界 ≥ 0.50 → 池化主瓶颈；0.30–0.70 → 共同瓶颈；η < 0.30 **且来自算子 S** → 表征在 80 m 层已丢失信号。U 单元不得落第三档；U 低而 S 不低时结论为「度量需要有向化」。

**分母下限**：`R_F3 − R_pool ≥ 0.15` 才报 η；0.05–0.15 仅进附表且须自助 CI 宽度 ≤ 0.30。

**多重比较**：Holm 仅用于 `ARM_VS_F3`（ΔR@5，双侧，按证据组分别校正，组内 m = 4）；三档判定不受 Holm 影响。

**参照产品**：Dynamic World trees 概率降幅替代 GLAD-S2，Q4 聚合锁定为中位数；Dynamic World 同为 Sentinel-2 光学逐景分类，不构成独立于光学的参照。AEF 走 GCS 上的 int8 COG，不需要 Earth Engine。

**退化季度**：2020Q1 在冻结 65% 云量上限下无合格景（0/961 格通过），2022Q1 仅 1 景且 AOI 云量 93.9%（139/961，14.5%）。均保留季度、不放宽上限。7 个判定臂只用 Q4 配对，不受影响；受影响的仅为旧滑窗基线。

**人工判读**：分层 (区域 × 分数五分位)、seed 20261206、样本清单哈希先于任何图集导出落盘、图集隐去层信息并随机打乱、双人盲判、Cohen's κ ≥ 0.60。

## 冻结标识

| 项 | 值 |
|---|---|
| 生效协议 | `ABLATION_TRANSFER_20261206` / schema **v1.7** |
| **生效冻结文件 sha256** | `1a626bbf2bfe01bcfe28501a095a9a12a95ec8b161be04e8bd8a9f02e20b9b2e` |
| 文件 | `ABLATION_CRITERIA_LOCKED_v1.7.json` |
| v1.7 冻结时刻（UTC） | 2026-12-07T02:56:31Z |
| 被取代协议 | v1.6 `c1ed0aa0390ffb8ad527ee4fd0390f3577cc71f2deff1553c55b39dc0b6580da`、v1.5 `d8b75018f74d5107193bfe357311f3054dce5967a50bf8faf81e28fd3c16066a`，均只读保留 |
| 链式清单 | `FREEZE_MANIFEST.jsonl`，只追加、每条含 `prev_sha256`；以随本登记上传的附件为准，记录数与链头请从附件末行现场复核（清单提交后仍会继续追加，不在此固定序号） |
| 外部锚点 | 私有仓库 `https://github.com/yeston463/forest-prereg`（private=true）；逐次服务器端推送时间见清单 `PUSHED` 记录，取自 `repos/yeston463/forest-prereg/activity`，不使用客户端提交时间 |
| 构建状态 | **已建图封存、未读标签、未打分**：24/24 季共 73 个栅格，0 场景读取失败；`support_mask` 23,064 行 / 19,819 通过，sha256 `dee0cbb12a5156b14cfb351b472e2d51a3ba423f9988a69acf93b9ba3c51802b`；`labels_read=NONE`、`scoring=NOT_PERFORMED` |
| 逐臂读取状态 | dNBR_F3 / I0_U / I0_S / AEF_U / AEF_S / pooled_I0 / pooled_AEF 所需输入齐备；Dynamic World 与 LandTrendr 受 Earth Engine 项目未注册阻塞，尚不可读 |

## 后续变更政策

v1.7 为最后一次规则修订。此后直到读标签、回退计数与任何打分完成，不再改任何规则；只允许机械执行、按 PENDING 追加哈希、追加外部锚点。任何进一步改动须新建 v1.7 并重新预注册。

---

## 操作步骤

1. osf.io → 新建项目 → Registrations → New registration → Preregistration。
2. 粘贴上文；上传以下附件：`ABLATION_CRITERIA_LOCKED_v1.7.json`（生效文件）、`ABLATION_CRITERIA_LOCKED_v1.7.sha256`、`ABLATION_CRITERIA_LOCKED_v1.6.json`、`ABLATION_CRITERIA_LOCKED.json`（旧版只读历史）、`FREEZE_MANIFEST.jsonl`、`DEVIATIONS.md`。
3. 提交后记录 DOI，然后（**用 `--event`，不要用 `--artifact`**；后者要求先有 PENDING 记录，会被拒绝）：

```bash
cd data/reports_v2/ablation_freeze_20261206
python append_freeze_manifest.py --event \
  --artifact EXTERNAL_ANCHOR --status OSF_REGISTERED \
  --path "osf:10.17605/OSF.IO/XXXXX" --sha256 <DOI 页面显示的注册版本哈希> \
  --note "OSF 预注册完成，DOI=10.17605/OSF.IO/XXXXX；注册时刻 <页面时间>；锚定协议为 v1.7 / 1a626bbf…。至此 scoring_hold 的 git 与 OSF 两个条件均满足。"
```

4. 追加后重新 `--verify` 并归档，再把 `FREEZE_MANIFEST.jsonl` 与 `OSF_PREREGISTRATION.md` 同步到 `data/prereg_stage/forest-prereg/` 后推送，让该条记录也进入外部锚点。此后才运行 `label_count`。
