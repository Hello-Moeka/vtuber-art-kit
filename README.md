<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://shieldcn.dev/header/gradient.svg?title=vtuber-art-kit&subtitle=B%E7%AB%99%E8%99%9A%E6%8B%9F%E4%B8%BB%E6%92%AD+AI+%E7%BE%8E%E6%9C%AF%E7%B4%A0%E6%9D%90%E4%B8%8E+Agent+Skill&logo=bilibili&align=center&mode=dark" />
    <img alt="vtuber-art-kit — B站虚拟主播 AI 美术素材与 Agent Skill" src="https://shieldcn.dev/header/gradient.svg?title=vtuber-art-kit&subtitle=B%E7%AB%99%E8%99%9A%E6%8B%9F%E4%B8%BB%E6%92%AD+AI+%E7%BE%8E%E6%9C%AF%E7%B4%A0%E6%9D%90%E4%B8%8E+Agent+Skill&logo=bilibili&align=center&mode=light" />
  </picture>
</p>

<p align="center">
  面向 B 站虚拟主播（VUP）的封面、周表与透明名字 Logo 一体化创作方案库与可安装 Agent Skill（<code>vtuber-art</code>）。
</p>

<p align="center">
  <a href="#支持素材与交付模式">支持素材</a> ·
  <a href="#核心工作流">核心工作流</a> ·
  <a href="#统一渲染入口与-524-容错">统一渲染入口</a> ·
  <a href="#图片源与模型能力矩阵">能力矩阵</a> ·
  <a href="#仓库目录结构">目录结构</a> ·
  <a href="#安装配置与使用方式">快速开始</a> ·
  <a href="#许可证">许可证</a>
</p>

<p align="center">
  <a href="./LICENSE">
    <img alt="License AGPL-3.0" src="https://shieldcn.dev/github/license/Hello-Moeka/vtuber-art-kit.svg?variant=secondary" />
  </a>
  <a href="./skill_vtuber_art/SKILL.md">
    <img alt="Skill vtuber-art" src="https://shieldcn.dev/badge/Skill-vtuber--art-52525b.svg?variant=secondary" />
  </a>
  <a href="./skill_vtuber_art/scripts/render_cover.py">
    <img alt="Python 3.10+" src="https://shieldcn.dev/badge/Python-3.10%2B-52525b.svg?variant=secondary" />
  </a>
  <a href="./skill_vtuber_art/references/design-cards.jsonl">
    <img alt="Design Cards 503" src="https://shieldcn.dev/badge/Design_Cards-503-52525b.svg?variant=secondary" />
  </a>
</p>

---

**`vtuber-art-kit`** 将 503 条 B 站 VUP 高赞视觉样本的结构化拆解、风格池路由与可执行的 OpenAI-compatible 图像生成/编辑工作流打包在一起：核心交付物 [`skill_vtuber_art/`](./skill_vtuber_art) 可直接作为 Agent Skill 安装使用，围绕「先查卡避重 → 给 3 个美术方向提案 → 统一入口一次成图直出 → 按需透明分层或 16:9 派生」运转。

## 支持素材与交付模式

[`skill_vtuber_art/modes/`](./skill_vtuber_art/modes) 将需求路由至 5 类常见 VUP 视觉交付模式，统一由生图模型一次生成完整光栅 PNG（不使用 HTML/Playwright 拼接或矢量导出）：

| 模式 ID | 交付类型 | 默认母版尺寸 | 核心场景与约束 | 规范文档 |
| --- | --- | --- | --- | --- |
| `live-cover` | 直播封面 / 活动海报 | `1440×1080`（4:3）<br>海报按需 `3:4` | 单立绘、参考图仿做（`--style-ref`，防恐怖谷材质约束）、双人同框、QQ 抽象草稿/大头系列、实景融合（`--scene-ref`）与无字净版衍生 | [`modes/live-cover.md`](./skill_vtuber_art/modes/live-cover.md) |
| `clip-cover` | 切片封面 / 普通视频封面 | `1440×1080`（4:3） | 直播截图直改去 UI、视频/绿幕抽帧、头顶与兽耳防裁切、中央 75% 安全区及右下角时长标避让 | [`modes/clip-cover.md`](./skill_vtuber_art/modes/clip-cover.md) |
| `song-cover` | 歌切封面 | `1440×1080`（4:3） | 与 PV 底图解耦、曲风意境构图、手机 `320px` 清晰定制字标（反 AI 特效与过素）、默认不擅加技术角标及脏图反推纯文生图 | [`modes/song-cover.md`](./skill_vtuber_art/modes/song-cover.md) |
| `weekly-schedule` | 直播周表 | `1440×1080`（4:3） | 一次生成完整周表，默认哑光平涂/日系手账质感，禁用浅底白字低对比标签 | [`modes/weekly-schedule.md`](./skill_vtuber_art/modes/weekly-schedule.md) |
| `name-logo` | 透明名字 Logo / 透明文字层 | `1536×1024`（横）<br>`1024×1536`（竖） | 真 RGBA 透明底 PNG，支持立绘与直播间 UI 整屏截图参考及双方案融合，严禁画出人物或背景板 | [`modes/name-logo.md`](./skill_vtuber_art/modes/name-logo.md) |

> [!TIP]
> **单图优先、按需拆层与无字净版**：常规封面与周表默认先在同一次请求中一次性输出完整成品并直接交给用户人工验收；仅在用户明确要求「把人物和文字/背景拆开」后，才通过 `--no-character` 与 `--transparent` 分别派生纯底图和透明文字层。基于已满意带字成品也支持通过 `--edit-base` 衍生无字净版（保留立绘固有贴纸文字、另存独立文件不覆盖原版）。

---

## 核心工作流

![vtuber-art 从需求到成图工作流](./assets/readme/workflow.svg)

1. **需求锁定、立绘确认与设计卡避重**：根据模式读取 [`modes/*.md`](./skill_vtuber_art/modes) 锁定母版比例与逐字文案（封面/海报/周表缺立绘先确认是否补传，避免无立绘空跑草稿），调用 [`scripts/design_cards.py`](./skill_vtuber_art/scripts/design_cards.py) `pick`（兼容 `--query` 别名）检索 [`design-cards.jsonl`](./skill_vtuber_art/references/design-cards.jsonl)（503 条样本）及角色历史，防止版式与构图撞车。
2. **三方向提案与出图前门禁**：提出 3 个差异化美术方向（启用**全品类去 AI 味 + 防“太素”平衡线**，既禁用 3D 塑料高光与廉价发光描边，也拒绝小号干瘪默认宋体与静态视频底图硬贴字），用户选定后通过 [`出图前检查表.md`](./skill_vtuber_art/出图前检查表.md) 并写入 UTF-8 提示词文件。
3. **统一渲染入口与校验**：通过 [`scripts/render_cover.py`](./skill_vtuber_art/scripts/render_cover.py) 调用 [`scripts/image_api.py`](./skill_vtuber_art/scripts/image_api.py)，自动执行多图角色隔离、脏参考图 `--from-description` 反推纯文生图、推荐并发度 **≤ 2**、`HTTP 524` 超时自动重试、`n=1` 多返图容错与 [`scripts/inspect_output.py`](./skill_vtuber_art/scripts/inspect_output.py) 落盘校验（含透明通道、`1.5%` 比例容差与 `image-manifest.json` 一致性核查）。
4. **快速直出与按需派生**：API 返回母版并完成落盘校验后直接交付原图与路径供人工验收；仅在用户需要时调用 [`scripts/crop_cover.py`](./skill_vtuber_art/scripts/crop_cover.py) 派生 16:9 无损 PNG、[`scripts/qa_preview.py`](./skill_vtuber_art/scripts/qa_preview.py) 生成质检拼图或 `--edit-base` 衍生无字净版，并通过 `design_cards.py record` 登记交付历史（纯文生图母版附带 `--allow-generation`）。

---

## 统一渲染入口与 524 容错

[`skill_vtuber_art/scripts/render_cover.py`](./skill_vtuber_art/scripts/render_cover.py) 是本套件唯一的标准化生图/改图封装入口，会自动按优先级查找本地 `scripts/image_api.py`、同级或共享 `openai-compatible-imagegen/scripts/image_api.py`（通过 `--check-config` 探测可用配置）。

| 机制 / 参数 | 默认行为 | 设计说明 |
| --- | --- | --- |
| 默认模型与画质 | `--model gpt-image-2.6-sunburst`<br>`--quality max` | 兼顾中文复杂字形、立绘身份保持、真 RGBA 透明通道与 4:3 排版稳定性 |
| 请求超时与 `524` 重试 | `--timeout 240`（`image_api.py` 默认 `1800`）<br>`--retry-524 2`（间隔 `2.0s`） | 仅针对 `HTTP 524` 网关超时自动重发，最多额外重试 2 次；`quality=max` 并发度建议 **≤ 2**（3 张及以上分批或串行） |
| 非超时错误处理 | 直接报错退出 | 遇 `400`/`401`/`403`/`404`/`415`/`500`/`503` 或耗尽重试后如实汇报，**绝不私自静默切换模型** |
| 输入分工与隔离 | `--input`、`--style-ref`、`--scene-ref`、`--edit-base` | 自动注入对应 `--image-role` 角色说明，隔离参考图原人物/水印/直播间 UI |
| 透明、反推与无人物模式 | `--transparent`、`--from-description`、`--no-character` | `--transparent` 自动附带 `--background transparent --format png` 并校验 `alpha` 像素；`--from-description` 支持脏参考图改走反推简洁人设纯文生图 |
| `n=1` 多返图容错与目录安全 | 强制空 `--output-dir` | 每次请求隔离独立空目录；`n=1` 偶发多返图自动保留首张并记录 `provider_returned_count`；`image-manifest.json` 严格剔除 `prompt` 与任何 Key/Token 字段 |

> [!IMPORTANT]
> 在 Windows PowerShell 5.1 环境下，多行中文与引号极易在命令行截断，请始终先将提示词保存为 UTF-8 文本，再使用 `python -X utf8 scripts/render_cover.py --prompt-file prompt.txt ...` 提交。

---

## 图片源与模型能力矩阵

以下能力表基于 `2026-12-16` 在 `media.a6api.net` 端点使用 `512×512` PNG 与同尺寸 RGBA PNG mask 的全量实测结果（源码常量见 [`image_api.py`](./skill_vtuber_art/scripts/image_api.py#L39-L65)，完整记录见 [`provider-capability-matrix.md`](./skill_vtuber_art/references/provider-capability-matrix.md)）：

| 模型 ID | 文生图 | 参考图编辑 | Mask | 透明生成 | 透明编辑 | 批量 `n=2` | 在 `vtuber-art` 中的定位 |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | --- |
| `gpt-image-2.6-sunburst` | ✅ | ✅ | ✅ | ✅ 真 RGBA | ✅ 真 RGBA | ✅ | **默认唯一推荐基线**（`1440×1080 max` 实测返回 `1445×1088` 4:3） |
| `gpt-image-2.6-flare` | ✅ | ✅ | ✅ | ✅ 真 RGBA | ✅ 真 RGBA | ✅ | 速度优先备选（`--priority speed` 首选，全项 `b64_json` 返回） |
| `gpt-image-2.5-sunburst` | ✅ | ✅ | ✅ | ✅ 真 RGBA | ✅ 真 RGBA | ✅ | 兼容备选（需显式 `--model` 指定） |
| `gpt-image-2.5-flare` | ✅ | ✅ | ✅ | ✅ 真 RGBA | ✅ 真 RGBA | ✅ | 兼容备选 |
| `gpt-image-2` | ✅ | ✅ | ✅ | ✅ 真 RGBA | ✅ 真 RGBA | ✅ | 旧工作流兼容（最高支持到 `quality=high`） |

- **真 RGBA 透明通道原生可用**：`media.a6api.net` 上上述 5 款 GPT Image 2.x 模型在 `generations` 与 `edits` 两种路径下均能稳定返回带 `alpha` 通道的真透明 PNG（`alpha_min=0`）。
- **`n=1` 与并发策略**：高并发压测下 `n=2` 偶发返回数量波动，脚本固定按 `n=1` + 独立空目录出图（偶发多返图自动保留首张并打印 warning）；`quality=max` 建议并发度 **≤ 2**（3 张及以上采用 2 路分批或串行队列）。
- **4:3 微幅对齐兼容**：请求 `1440×1080` + `quality=max` 时接口常对齐返回 `1445×1088` 或 `1448×1086`，[`inspect_output.py`](./skill_vtuber_art/scripts/inspect_output.py)（相对容差 `1.5%`）与 [`crop_cover.py`](./skill_vtuber_art/scripts/crop_cover.py) 均已内置兼容。

<details>
<summary>查看其余 `/models` 图像生成模型探测记录（2026-12-16，非 GPT Image 2.x 系列）</summary>

- `gpt-image-2.5`、`gpt-image-1.5`、`gpt-image-1`、`grok-imagine-image-2.0`、`grok-imagine-image-pro`：`generation (n=1)` 与 `edit (n=1)` 均返回 `200`（Grok 系列返回 `1024×1024` URL）。
- `flux-3-image`：`generation` 成功（`1024×1024`），`edit` 遇 `HTTP 503` 路由熔断。
- `flux-3-image-klein`：`generation` 成功（`1024×1024`，耗时 126.6s），`edit` 返回 `HTTP 404`。
- `grok-imagine-image-lite`：`generation` 成功（`832×1248`），`edit` 返回 `HTTP 415`。
- `grok-imagine-image`：`generation` 报 `HTTP 400`，`edit` 报 `HTTP 415`。

> 非 GPT Image 2.x 系列暂不加入 `image_api.py` 的 `AUTO_MODEL` 自动选择矩阵；如需调用，请显式传递 `--model`。

</details>

---

## 仓库目录结构

| 路径 | 内容与职责 |
| --- | --- |
| [`skill_vtuber_art/`](./skill_vtuber_art) | 可直接分发/安装的 `vtuber-art` Skill 本体，包含 [`SKILL.md`](./skill_vtuber_art/SKILL.md)、5 个模式指南 [`modes/`](./skill_vtuber_art/modes)、风格池与能力文档 [`references/`](./skill_vtuber_art/references)、核心脚本 [`scripts/`](./skill_vtuber_art/scripts)、[`出图前检查表.md`](./skill_vtuber_art/出图前检查表.md) 及示例成品 [`examples/`](./skill_vtuber_art/examples) |
| [`tools/`](./tools) | 样本采集（`collect_samples.py`、`supplement_v4.py`）、设计卡索引构建（`build_design_cards.py`）、单元测试（`test_design_cards.py`）、联系表生成（`make_contact_sheets.py`）与目录审查脚本 |
| [`samples/`](./samples) | 503 条高赞封面样本库（`manifest.json`、`samples.csv`、`raw/`、`previews/`、`review/`） |
| [`research/`](./research) | `408_prompt_source/` 样本精读观察、分类标准、母题分层与设计卡总览 |
| [`T1T3实测/`](./T1T3%E5%AE%9E%E6%B5%8B) · [`T1T3实测-第二套/`](./T1T3%E5%AE%9E%E6%B5%8B-%E7%AC%AC%E4%BA%8C%E5%A5%97) | T1 封面 / T2 周表 / T3 透明 Logo 多轮实测提示词与成品归档 |
| [`assets/readme/`](./assets/readme) | README 配套手绘流程图（[`workflow.svg`](./assets/readme/workflow.svg)） |
| [`复盘整理_2026-11-26.md`](./复盘整理_2026-11-26.md) | P0–P4 样本整理与 Skill 交付阶段复盘记录 |
| [`LICENSE`](./LICENSE) | `AGPL-3.0-only` 开源许可证全文 |

<details>
<summary>展开 <code>skill_vtuber_art/</code> 内部脚本与参考池明细</summary>

- **脚本层（`skill_vtuber_art/scripts/`）**：
  - `render_cover.py`：统一出图与改图入口（4:3 母版、多图参考角色注入、透明通道、自动校验）
  - `image_api.py`：OpenAI-compatible Images API 客户端（`--check-config`、`--check-connection`、`--dry-run`、`--retry-524`）
  - `inspect_output.py`：图像解码、RGBA alpha 统计与 `image-manifest.json` 一致性核查
  - `crop_cover.py`：由 4:3 母版无损裁切派生 16:9 PNG（支持 `--top` 纵裁偏移）
  - `qa_preview.py`：按需生成 `cover`（16:9 安全框 + 手机 320px + 时长标框）、`transparent`（四底色对比）与 `sheet`（多图联系表）预览
  - `design_cards.py`：设计卡检索（`pick`）与角色交付历史记录（`record`）
- **参考与风格池（`skill_vtuber_art/references/`）**：
  - `design-cards.jsonl`（503 条样本设计卡）、`pools/POOL-MAP匹配规则.md` 及 `F1`–`F6` / `S1` / `S2` / `W` / `W2` / `G` / `L5b` 风格池
  - `prompt-router.md`、`prompt-library-v2.md`、`motif-two-layers.md`、`negative-regression.md`、`hard-regression.md`、`retrieval-fewshot-diversity.md`、`gpt-image-models.md`、`provider-capability-matrix.md`

</details>

---

## 安装、配置与使用方式

### 1. 安装 Skill 与运行依赖

- **Python 环境**：Python `3.10+`（脚本使用联合类型标注 `X | Y`；仓库测试基于 Python 3.13 验证），需安装 `Pillow`（用于图像校验、16:9 裁切与质检预览）：

```bash
pip install pillow
```

- **作为 Agent Skill 安装**：将 [`skill_vtuber_art/`](./skill_vtuber_art) 目录整体复制或软链接为你的 Agent Skills 目录中的 `vtuber-art`（例如 `~/.agents/skills/vtuber-art` 或 `~/.codex/skills/vtuber-art`）。

### 2. 配置 Images API 凭据

`image_api.py` 会按顺序读取环境变量，或加载以下位置的 `.env.local`（不覆盖已有进程环境变量；API Key 切勿提交进仓库）：

1. `IMAGE_API_ENV_FILE` 指定的路径
2. `skill_vtuber_art/.env.local`
3. 同级或 `$CODEX_HOME`、`~/.agents`、`~/.codex`、`~/.claude`、`~/.gemini` 等常见 Agent Skills 根目录下的 `openai-compatible-imagegen/.env.local`

```dotenv
IMAGE_API_BASE_URL=https://media.a6api.net/v1
IMAGE_API_KEY=
# 可选：留空或 auto 时按实测能力矩阵自动选择
IMAGE_MODEL=gpt-image-2.6-sunburst
# 可选：自定义设计卡角色历史存储目录（默认 ~/.codex/vtuber-art-history）
VTUBER_ART_HISTORY_DIR=
```

配置完成后，可在 `skill_vtuber_art/` 目录运行离线配置检查与只读连通性检查：

```bash
python -X utf8 scripts/image_api.py --check-config
python -X utf8 scripts/image_api.py --check-connection
```

### 3. 常用出图与验收命令

以下示例均在 `skill_vtuber_art/` 目录下执行（确保每次 `--output-dir` 指向空目录）：

```bash
# 1. 检索角色历史与同类设计卡（避免版式重复）
python -X utf8 scripts/design_cards.py pick --character mint-cat --mode live-cover --pool F34 --terms 杂谈 近景

# 2. 单立绘 / 多图参考封面出图（默认 gpt-image-2.6-sunburst + quality=max + 524 重试 2 次）
python -X utf8 scripts/render_cover.py --input 立绘.png --style-ref 参考图.jpg --prompt-file prompt.txt --output-dir out_cover

# 3. 定向局部二改（锁死原成品其余构图与人物）
python -X utf8 scripts/render_cover.py --edit-base out_cover/image-1.png --prompt-file revise.txt --output-dir out_revise

# 4. 透明名字 Logo / 透明文字层（可选附带 --input 提取配色但不画人物）
python -X utf8 scripts/render_cover.py --transparent --prompt-file logo_prompt.txt --output-dir out_logo

# 5. 脏参考图改走反推简洁人设纯文生图并登记历史
python -X utf8 scripts/render_cover.py --from-description --prompt-file clean_prompt.txt --output-dir out_gen
python -X utf8 scripts/design_cards.py record --character mint-cat --mode song-cover --delivery out_gen/image-1.png --allow-generation --layout 居中近景 --title-position 左侧 --palette 晴空蓝白

# 6. 按需派生 16:9 横版或生成质检预览图
python -X utf8 scripts/crop_cover.py out_cover/image-1.png delivery/wide_16x9.png
python -X utf8 scripts/qa_preview.py cover out_cover/image-1.png qa_cover.png
```

<details>
<summary>展开 <code>render_cover.py</code> 常用参数速查</summary>

| 参数 | 说明 | 默认值 |
| --- | --- | --- |
| `--input` / `--image` | 输入立绘或底图（双人同框可重复传入，建议搭配 `--image-role`） | `[]` |
| `--style-ref` / `--scene-ref` | 风格构图参考图 / 场景氛围参考图（自动注入剥离原人物与 UI 约束） | `[]` |
| `--edit-base` | 局部二改基图（仅改点名区域，锁死其余构图） | `[]` |
| `--prompt-file` | 从 UTF-8 文件读取提示词（推荐，避免命令行引号与换行截断） | — |
| `--no-character` | 允许无人物纯背景/纯文字输出（仅用户要求拆层时使用） | `False` |
| `--from-description` | 别名 `--allow-generation`；脏参考图时允许按反推简洁人设纯文生图（不传 `--input`） | `False` |
| `--transparent` | 请求真 RGBA 透明底 PNG（默认 `1536x1024`） | `False` |
| `--size` | 输出分辨率 `WIDTHxHEIGHT` | `1440x1080`（透明模式 `1536x1024`） |
| `--model` / `--quality` | 模型 ID 与画质档位 | `gpt-image-2.6-sunburst` / `max` |
| `--timeout` | 单次请求超时秒数 | `240` |
| `--retry-524` | 遇 `HTTP 524` 网关超时最大自动重试次数（`0` 关闭） | `2` |
| `--dry-run` | 脱敏打印请求预览，不实际联网请求 | `False` |

</details>

---

## 研究索引重建与测试

修改 [`research/408_prompt_source/`](./research/408_prompt_source) 中的观察记录或 [`tools/build_design_cards.py`](./tools/build_design_cards.py) 后，可在仓库根目录重建设计卡索引并运行单元测试：

```bash
python tools/build_design_cards.py
python -m unittest discover tools -p "test_*.py"
```

---

## 许可证

本项目采用 [`AGPL-3.0-only`](./LICENSE) 许可证开源。
