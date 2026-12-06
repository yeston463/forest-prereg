# forest-prereg — 表征消融预注册（证据仓库）

私有仓库。只存协议与证据，不存数据、标签、模型权重、凭据。

## 内容

| 文件 | 作用 |
|---|---|
| `ABLATION_CRITERIA_LOCKED.json` | 冻结协议（v1.5，含全部判据、单位、回退规则、计数闸门） |
| `ABLATION_CRITERIA_LOCKED.md` | 同一协议的说明版，含可直接引用的方法段落与写作红线 |
| `ABLATION_CRITERIA_LOCKED.sha256` | 冻结文件的 sha256 |
| `FREEZE_MANIFEST.jsonl` | 只追加清单：seal、PENDING/RESOLVED 哈希、外部锚点；seq 9 起链式 |
| `attest/*.txt` | 每次 `--verify` 的带时间戳输出（建图前存证） |
| `append_freeze_manifest.py` | 追加器：校验 seal 与链、拒绝无 PENDING 的直写 |
| `tools/check_lock.py` | 站点一致性校验器（复算 8 个过门候选与距离序位） |
| `OSF_PREREGISTRATION.md` | OSF 注册文本（待提交，DOI 回填进 manifest） |

## 为什么单独建库

主工作目录的 git 历史里有稿件、PDF、结果表；把整段历史推上来会同时带入非协议内容。本库是重新初始化的独立历史，只含上面列出的文件，总计约 110 KB。

## 校验方式

```bash
sha256sum -c ABLATION_CRITERIA_LOCKED.sha256     # 冻结文件字节未变
python append_freeze_manifest.py --verify        # seal + 链式完整性 + 仍 PENDING 的项
python tools/check_lock.py                       # 站点序位与坐标复算（需主工程的候选登记表）
```

`--verify` 会逐条重算 `prev_sha256`；任何中间记录被删改都会 `CHAIN FAIL`。

## 时间戳说明

Git 的 author/committer 时间由客户端写入，可被任意设置，**不作为锚点**。锚点取 GitHub 服务端的推送事件时间（`repos/{owner}/{repo}/events` 的 `created_at` 与仓库的 `pushed_at`），记入 `FREEZE_MANIFEST.jsonl` 的 `EXTERNAL_ANCHOR` 记录。

## 状态

- 冻结：v1.5，seal seq 11，`d8b75018f74d5107193bfe357311f3054dce5967a50bf8faf81e28fd3c16066a`
- 构建：未开始（0 像元、0 合成、0 标签读取、0 拟合、0 次 S 拟合）
- 待办：OSF 注册（DOI 回填）
