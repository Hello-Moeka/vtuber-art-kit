---
name: vtuber-art
description: 为 B 站虚拟主播制作直播封面、切片封面、歌切封面、周表或透明名字 Logo。支持按角色立绘和文案先提三个美术方向，再用所选方向一次成图。
metadata:
  short-description: VTuber 封面、周表与透明名字标
---

# VTuber 美工

## 封面母版与一次生成

“视频封面”默认按切片封面接单，明确翻唱或歌切则走歌切模式。直播、切片、歌切及周表默认请求 1440×1080 的 4:3 母版。只有用户明确另定母版尺寸时才覆盖。选“1/2/3”只选美术方向，沿用本单的原图、尺寸、文案和删改要求。

有立绘时将**用户原图**交给下方 `render_cover.py`。选定方向后，在同一次编辑请求中完成主体、背景、所有标题和指定元素移除。“去掉右下小人、不要重绘主体”一并写入整图编辑提示，验收时对照原图检查保留项和删去项。禁止自行改走本地贴人物、排字、画背景，或先生成空背景再拼成母版。接口失败时报告实际失败。生成式编辑无法保证逐像素相同；若用户明确要求像素级复用，同时又要求整图生成，先说明限制并确认优先项。

母版交付使用 API 返回文件或其原样副本。需要 16:9 时才由同一母版派生，先交代母版和派生版的实测尺寸。出图前把关键字和五官放在可裁区域。原图尺寸、平台常见尺寸、提案中的“横版”都不会自行更改母版比例。

## 从需求到成图

1. 确定素材类型，读对应说明：[直播](modes/live-cover.md)、[切片](modes/clip-cover.md)、[歌切](modes/song-cover.md)、[周表](modes/weekly-schedule.md)、[Logo](modes/name-logo.md)。列出此次**允许上图的逐字文案**，保留人名、歌名、标点和已给的排期。角色以用户立绘为准，只对主体等比缩放、移动、裁剪或旋转。
2. 按[设计卡检索与历史](references/retrieval-fewshot-diversity.md)查询该角色同类成品和本次主题的设计卡。卡片用来观察字形、阅读顺序和留白；拟好自己的方案再写提示词。角色参考图只承担身份约束，样本中的人物、文案和平台元素不随卡带入。
3. 给三个简短的**文字方向**。每个说明第一眼看哪里、接着读什么，以及人物与文字各占哪里；按需要补充字形、色彩或材质。固定用户要保留的品牌色和系列元素。三个提案在缩略图里应能凭构图或信息层级区分。允许 LLM 提出样本库外的构图和场景。用户选定一个方向后作图；已点名方向、指定系列模板或明确委托代选时直接按该要求推进。
4. 把角色约束、已选构图和逐字文案写成一条完整提示词，通过[出图检查表](出图前检查表.md)。封面主次清楚，字避开五官和右下时长标。需要双比例时在 4:3 母版中央 75% 高度内保住关键字和五官，单次生成母版后派生 16:9。
5. 检查实际交付文件与缩略图，核对字、脸和裁切。通过后用检索脚本的 `record` 记录这张成品的实际构图、标题位置、色彩和用过的卡 ID。仅完成文字提案时不写交付历史。

## 生图调用

以下路径相对于本 Skill 目录。使用已配置的 Images API，脚本从进程环境或所在 Skill 的本地配置加载连接信息。`python scripts/image_api.py --check-config` 可离线核对配置。若本包缺少独立配置，使用已配置的 openai-compatible-imagegen 的 scripts/image_api.py 运行同一组参数。PowerShell 中可将 $api 设为该脚本的绝对路径，用 python $api --check-config 核对，再用 python $api 替代下列命令的脚本入口。每次一个空输出目录、一张图。失败时保留错误供诊断。

- 有立绘的封面、周表统一执行 `python scripts/render_cover.py --input 立绘.png --prompt $p --output-dir $out`。入口自动选择已配置脚本，固定一次带立绘的 edit、Sunburst 2.6、max、一张。仅用户明确指定其他母版尺寸时加 `--size 宽x高`。
- 透明 Logo 使用 `python scripts/image_api.py --model gpt-image-2.6-sunburst --quality max --background transparent --format png --prompt $p --output-dir $out`。按实际文件核查透明像素和透明边缘。
- 封面交付前执行 `python scripts/inspect_output.py $out --cover-master 交付母版.png`，校验编辑清单、实际比例和母版文件一致性；显式改尺寸时加同值 `--request-size`。Logo 用原有 `python scripts/inspect_output.py $out`。需派生裁切版本时用 `python scripts/crop_cover.py 母版.png 交付目录/横版.png`。默认居中，可用 `--top 像素行` 上下调整。预览裁后标题与五官，必要时改用同一母版扩边。派生图放在 API 输出目录之外。提供商调用细节见[参数参考](references/provider-capability-matrix.md)。

历史 T1/T2/T3 成品在 `examples/`，可用于比较同题设计。设计卡中的证据来自既有样本精读。成品是否合格以本次文件逐项实检为准。
