# GPT Image 模型与参数说明

本说明结合官方 API 契约与 `vtuber-art` 在当前 `media.a6api.net` 端点上的实测经验整理。底层能力边界详见 [Provider 能力矩阵](provider-capability-matrix.md)。

## 模型选择表

| 型号 | 精确 API Model ID | 在 `vtuber-art` 中的定位 |
| --- | --- | --- |
| 2.6 Sunburst | `gpt-image-2.6-sunburst` | **本技能默认唯一推荐模型**（配合 `quality=max`）：中文复杂字形、立绘身份保持、透明通道与 4:3 排版最稳定 |
| 2.6 Flare | `gpt-image-2.6-flare` | 速度优先备选（仅用户显式要求速度优先时使用） |
| 2.5 Sunburst | `gpt-image-2.5-sunburst` | 兼容备选（需显式 `--model` 指定） |
| 2.5 Flare | `gpt-image-2.5-flare` | 兼容备选 |
| Image 2 | `gpt-image-2` | 旧工作流兼容（仅支持到 `quality=high`，不支持 `xhigh`/`max`） |

> 遇 `400`/`401`/`403`/`503` 等非超时错误时，严禁私自切换模型重发；仅 `HTTP 524` 网关超时会按 `--retry-524`（默认 2 次）自动重试当前模型。

## 关键参数契约

| 参数 | 说明与 `vtuber-art` 约定 |
| --- | --- |
| `--mode` | `auto` / `generate` / `edit`（有 `--input` 或 `--mask` 时必须走 `edit`） |
| `--quality` | `2.5`/`2.6` 支持 `low`/`medium`/`high`/`xhigh`/`max`/`auto`；`render_cover.py` 默认固定 `max` |
| `--size` | 4:3 封面与周表默认 `1440x1080`（实测常对齐返回 `1445x1088` 或 `1448x1086`）；透明 Logo 默认 `1536x1024`（竖排可 `1024x1536`）；竖版海报可 `1080x1440` 或 `1024x1536` |
| `--background` | `transparent` 必须搭配 `--format png`（或 `webp`）；`media.a6api.net` 对 `generations` 与 `edits` 均实测返回真 RGBA PNG |
| `--n` | 建议固定为 `1`（每次独立空目录；多图需求通过并行多条 `n=1` 请求实现） |
| `--timeout` | `render_cover.py` 默认 `180` 秒 |
| `--retry-524` | 默认 `2`（仅对 `HTTP 524` 网关超时自动重试，0 为关闭） |

## 实操注意事项

1. **统一使用生图模型一次成图**：不使用 HTML/Playwright 或矢量流程；仅在单图生成后用户明确要求时再生成分层文件。
2. **禁止在 prompt 中写尺寸代替 `--size`**：必须由 `--size` 参数控制输出分辨率。
3. **多图输入必须搭配 `--image-role`**：当同时传入立绘、参考图、融合图时，按真实传入顺序标明每张图的职责，避免人物与参考图串位。
4. **不保存敏感凭据**：`image-manifest.json` 严格禁止写入 `prompt`、`api_key`、`authorization` 等字段；提示词一律使用 `--prompt-file` 读取，避免 PowerShell 5.1 引号与换行截断报错。
