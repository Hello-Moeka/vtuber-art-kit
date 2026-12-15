# B站虚拟主播（VUP）AI 美术素材制作与 `vtuber-art` Skill

面向 B 站虚拟主播（VUP）的直播封面、切片封面、歌切封面、周表与透明名字 Logo 制作方案研究库及可安装 Agent Skill（`vtuber-art`）。

## 仓库结构

| 路径 | 说明 |
| --- | --- |
| [`skill_vtuber_art/`](./skill_vtuber_art) | 可直接分发/安装的 `vtuber-art` Skill 本体（含 `SKILL.md`、`modes/`、`references/pools/`、`scripts/` 与示例成品） |
| [`samples/`](./samples) | 503 条高赞封面样本库（`manifest.json`、`samples.csv`、`raw/`、`previews/`、`review/`） |
| [`research/`](./research) | `408_prompt_source/` 精读观察、分类标准、母题分层与设计卡总览 |
| [`tools/`](./tools) | 样本采集、设计卡构建（`build_design_cards.py`）、索引校验与联系表生成脚本 |
| [`T1T3实测/`](./T1T3实测) · [`T1T3实测-第二套/`](./T1T3%E5%AE%9E%E6%B5%8B-%E7%AC%AC%E4%BA%8C%E5%A5%97) | T1 封面 / T2 周表 / T3 透明 Logo 多轮实测提示词与成品 |
| [`复盘整理_2026-11-26.md`](./复盘整理_2026-11-26.md) | P0–P4 样本整理与 Skill 交付阶段复盘记录 |

## `vtuber-art` Skill 能力（`skill_vtuber_art/`）

- **5 类交付模式（`modes/`）**：`live-cover`（直播封面）、`clip-cover`（切片封面）、`song-cover`（歌切封面）、`weekly-schedule`（周表）、`name-logo`（透明 RGBA 名字 Logo）。
- **设计卡检索与风格池（`references/pools/`）**：覆盖 F1–F6 / S1 / W / W2 / G 等风格池与负例/难例回归约束，出图前先给出 3 个文字方向再按所选方向生图。
- **生图与验收脚本（`scripts/`）**：
  - `python scripts/image_api.py --check-config`：离线校验 Images API 环境配置（支持自动回退读取同级 `openai-compatible-imagegen/.env.local`，API Key 不硬编码进仓库）
  - `python scripts/render_cover.py --input 立绘.png --prompt-file prompt.txt --output-dir ...`：统一出图入口（支持单图、多图 `--style-ref`/`--scene-ref`、局部 `--edit-base`、`--no-character` 与 `--transparent` 透明通道）
  - `python scripts/inspect_output.py ...` / `python scripts/qa_preview.py ...` / `python scripts/crop_cover.py ...`：manifest 与 RGBA alpha 核查、16:9 安全框/手机 320px/四底色透明质检预览生成与 16:9 派生裁切

## 研究索引重建与测试

在项目根目录运行：

```bash
python tools/build_design_cards.py
python -m unittest discover tools -p "test_*.py"
```

## 许可证

本项目采用 [`AGPL-3.0-only`](./LICENSE)。
