# Provider 能力矩阵

本矩阵记录当前配置的 OpenAI-compatible provider（`media.a6api.net`）的真实运行实测结果（不根据 `/models` 列表推断能力）。

## 2026-12-16 `media.a6api.net` 全量能力实测

使用 `512×512` PNG 输入图与同尺寸 RGBA PNG mask，对 `/v1/images/generations` 与 `/v1/images/edits` 进行实测：

| 模型 | 文生图 | 参考图编辑 | Mask | 透明背景生成 | 透明背景编辑 | 文生图批量 `n=2` | 编辑批量 `n=2` | Mask 批量 `n=2` | 实测备注 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `gpt-image-2.6-sunburst` | **是** | **是** | **是** | **是（真 RGBA）** | **是（真 RGBA）** | **是**（复测 2 张；并发下偶发 2 张） | **是** | **是** | **`vtuber-art` 默认定稿基线**；`1440×1080 max` 实测返回 `1445×1088`（4:3） |
| `gpt-image-2.6-flare` | **是** | **是** | **是** | **是（真 RGBA）** | **是（真 RGBA）** | **是** | **是** | **是** | 全项 `b64_json` 返回 |
| `gpt-image-2.5-sunburst` | **是** | **是**（复测通过；首测曾超时） | **是** | **是（真 RGBA）** | **是（真 RGBA）** | **是**（复测 2 张；首测曾返 1 张） | **是** | **是** | 存在 `b64_json` 与 `url` 混合返回 |
| `gpt-image-2.5-flare` | **是** | **是** | **是** | **是（真 RGBA，曾返 2 张）** | **是（真 RGBA）** | **是** | **是** | **是** | 存在 `b64_json` 与 `url` 混合返回 |
| `gpt-image-2` | **是** | **是** | **是** | **是（真 RGBA）** | **是（真 RGBA）** | **是** | **是**（复测 2 张；首测曾返 1 张） | **是** | 存在 `b64_json` 与 `url` 混合返回；`mask` 曾返回 `512×512` |

### 关键实测发现
1. **透明背景生成已原生可用**：与旧平台不同，`media.a6api.net` 上上述 5 个模型无论 `generations` 还是 `edits`，请求 `background=transparent` + `output_format=png` 均稳定返回带 `alpha` 通道的真 RGBA PNG（`alpha_min=0`）。
2. **`n=1` 与多返图容错**：高并发测试期间部分型号请求 `n=2` 偶发只返 1 张，或 `n=1` 偶发返 2 张（单测复核恢复正常），因此脚本固定按 `n=1` 独立空目录出图；`image_api.py` 已兼容 `n=1` 偶发多返图（自动保留首张并打印 warning，且在 manifest 记录 `provider_returned_count`）。
3. **4:3 分辨率对齐（正常）**：请求 `1440×1080` + `quality=max` 时，`gpt-image-2.6-sunburst` 实测返回 `1445×1088`（或 `1448×1086`），`inspect_output.py` 已采用相对容差 `1.5%` 兼容此类微幅对齐，`crop_cover.py` 同样兼容。
4. **2026-12-21 并发超时实测与跨目录配置探测**：`media.a6api.net` 上 `quality=max` 3 张及以上同时并发易挤占网关导致集体 `180s` 读超时，而单发仅约 `25s`；此外 `image_api.py` / `render_cover.py` 已支持自动探测 `~/.agents`、`~/.codex`、`~/.claude`、`~/.gemini` 下的 `openai-compatible-imagegen/.env.local`。

### 其余 `/models` 中标注 `image-generation` 的模型探测（2026-12-16）
- `gpt-image-2.5`、`gpt-image-1.5`、`gpt-image-1`、`grok-imagine-image-2.0`、`grok-imagine-image-pro`：`generation (n=1)` 与 `edit (n=1)` 均返回 `200`（Grok 系列返回 `1024×1024` URL）。
- `flux-3-image`：`generation` 成功（`1024×1024`），`edit` 遇 `HTTP 503` 路由熔断。
- `flux-3-image-klein`：`generation` 成功（`1024×1024`，耗时 126.6s），`edit` 返回 `HTTP 404`。
- `grok-imagine-image-lite`：`generation` 成功（`832×1248`），`edit` 返回 `HTTP 415`。
- `grok-imagine-image`：`generation` 报 `HTTP 400`，`edit` 报 `HTTP 415`。
> 非 GPT Image 2.x 系列暂不加入自动选择矩阵；如有需要可显式传入 `--model`。

## 运行容错与并发规则
- **`HTTP 524` 网关超时自动重试**：`image_api.py` 与 `render_cover.py` 默认开启 `--retry-524 2`（仅对 `HTTP 524` 超时自动重试，最多额外重试 2 次）。
- **其他错误不静默换模型**：遇 `400`/`401`/`403`/`404`/`415`/`500`/`503` 或耗尽 `524` 重试后直接报错退出，由用户决定下一步。
- **并发与超时策略**：推荐并发度 **≤ 2**（3 张及以上 `quality=max` 优先 2 路分批或串行队列），`render_cover.py` 默认 `--timeout 240`；每个任务使用独立空输出目录。

## 模型自动选择优先级
- **质量优先（默认 / `vtuber-art` 固定基准）**：`gpt-image-2.6-sunburst` → `gpt-image-2.6-flare` → `gpt-image-2.5-sunburst` → `gpt-image-2.5-flare` → `gpt-image-2`
- **速度优先（`--priority speed`）**：`gpt-image-2.6-flare` → `gpt-image-2.5-flare` → `gpt-image-2` → `gpt-image-2.6-sunburst` → `gpt-image-2.5-sunburst`
