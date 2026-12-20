---
name: vtuber-art
description: 为 B 站虚拟主播制作直播封面、切片封面、歌切封面、周表或透明名字 Logo。支持按角色立绘和文案先提三个美术方向，再用所选方向一次成图；也支持多图参考仿做、双人同框、竖版活动海报、定向二改以及纯背景/透明文字分层交付。
metadata:
  short-description: VTuber 封面、周表与透明名字标
---

# VTuber 美工

## 封面母版与生成原则

- **模式路由**：「视频封面」默认按切片封面接单，明确翻唱或歌切走歌切模式；活动海报支持按需求采用 3:4 竖版；其余封面与周表默认请求 `1440×1080`（4:3 母版）。仅用户明确另定母版尺寸时覆盖。用户回复 `1/2/3` 只选美术方向，沿用本单的原图、尺寸、文案与删改要求。
- **单次完整成图与按需分层原则**：
  - 所有生成任务除特殊要求外，统一使用生图模型一次性生成完整光栅 PNG（**不使用 HTML/Playwright，不做矢量/SVG 化**）。
  - 常规有立绘需求：将用户原图交给 `scripts/render_cover.py` 在**同一次编辑请求**中完成主体、背景、设计与全部逐字文案，禁止擅自降级为“生空背景再本地贴立绘/排字”。
  - **脏参考图「反推人设纯文生图」逃生舱**：若输入参考图存在明显杂色、毛线颗粒噪点、炸毛碎发或低清压缩伪影，或用户要求“先反推提示词再干净生成”，允许改走**先反推简洁干净人设 → `render_cover.py --from-description` 纯文生图**（登记历史时加 `--allow-generation`）。
  - **视频工程联动**：承接 `vtuber-clip` 或录播视频做封面时，先截取高清无 UI 表情帧（绿幕源则先去绿边抽透明立绘）作为 `--input`；**严禁直接拿视频静态背景插画硬贴大字敷衍交差**，封面须具备独立镜头张力或单曲平面构图。
  - **单图优先、仅在用户明确要求后拆层**：默认先一次性生成完整单图；**仅在单图生成后用户明确要求**（如「把文字和背景拆开」「把人物去掉我自己贴」）时，才生成纯背景无字底图（`--no-character`）或透明文字层（`--transparent`）。基于已满意带字成品衍生「去文字净版」时，用 `--edit-base 原成品.png` 仅清版面标题/时间/装饰条、保留立绘固有贴纸文字，**另存独立文件不覆盖带字版**。
- **多图参考与双人同框**：有「图1参考图 + 图2立绘」或「双立绘同框」需求时，使用多 `--input` 并明确每张图的角色（参考图只借构图/镜头/氛围，**严禁带入原人物、水印、白边与直播 UI**；立绘承担身份约束）。
- **比例与派生**：母版交付使用 API 返回文件或其原样副本（实测在 `media.a6api.net` 请求 `1440×1080` 时接口常对齐返回 `1445×1088` 或 `1448×1086`，均在精确 4:3 容差内，正常通过）。需要 16:9 时由同一 4:3 母版用 `crop_cover.py` 派生，出图前把关键字与五官置于中央 75% 高度安全区内。

## 从需求到成图

1. **定模式与逐字文案**：读对应模式说明：[直播](modes/live-cover.md)、[切片](modes/clip-cover.md)、[歌切](modes/song-cover.md)、[周表](modes/weekly-schedule.md)、[Logo](modes/name-logo.md)。**立绘缺失先确认**：封面/海报/周表任务若未收到主播立绘或视频截图，必须先确认是否补传立绘再出图，严禁无立绘空跑草稿（纯文字 Logo 或明确无角色概念图除外）。单列允许上图的**逐字文案**（未给文案且用户要纯图仿做/梗图时按无字接单，不擅自凑字；周表缺时间省去时间栏）。
2. **查卡与避重**：运行 `python scripts/design_cards.py pick --character <ID> --mode <mode> ...` 查询同类历史与设计卡。参考卡只借鉴版式、阅读顺序与留白，不移植参考卡的人物、衣物、文案与平台元素。细节指南见[检索与角色历史](references/retrieval-fewshot-diversity.md)。
3. **提三个差异化方向**：每个方向简明交代第一眼看点、阅读顺序、人物与字区占比、字形与配色。**去 AI 味 + 防“太素”三角平衡**：全部封面/海报/Logo/周表默认禁用 3D 塑料高光、廉价 WordArt 发光描边与炫光弧线；同时严防矫枉过正显得“太素”，拒绝小号干瘪系统默认宋体与空荡底图，提供大幅有设计感的定制艺术字标与自然光影/前景层次（Logo 与周表优先纯 2D 扁平矢量、手绘马克笔、像素或哑光手账感）。用户已点名模板、参考图仿做指定一版、同会话换新立绘延续刚满意系列风格，或授权多方向全出时直接推进。
4. **过检查表并统一出图**：提示词先写入 UTF-8 文件再用 `--prompt-file` 提交（避免 Windows PowerShell 5.1 多行中文/引号断参），通过[出图前检查表](出图前检查表.md)后调用 `scripts/render_cover.py`。
5. **快速直出展示与满意度收集**：API 返回成片并完成基础文件/清单落盘后，**立即直接向用户展示成品图与绝对路径，由用户进行人工检查**。**不要调用 `read_file` 做视觉自检、不要自动生成 `qa_preview.py` 质检拼图、也不要擅自返工重画**，以确保最快出片；`qa_preview.py` 与 `crop_cover.py` 仅在用户明确要求预览或派生 16:9 时按需执行。完成交付后用 `design_cards.py record` 记入历史（`--from-description` 纯文生图母版附带 `--allow-generation`）。**每次输出成片末尾必须附带简短的满意度提问与意见收集**（询问整体是否满意、构图/人物还原/字形配色是否贴合预期，以及需要如何二改或有哪些优化建议），用于后续迭代。

## 统一生图与验收命令

以下路径相对于本 Skill 目录；`image_api.py` 会自动读取本包、同级 `openai-compatible-imagegen` 或共享 `.env.local` 配置（可通过 `python scripts/image_api.py --check-config` 离线核对）。每次调用必须使用**空输出目录**。遇到 120 秒网关超时（`HTTP 524`）时脚本默认自动重试（`--retry-524 2`）；遇到其余错误（`400`/`401`/`403`/`500`/`503` 等）或耗尽重试次数时如实报告错误，**不私自换模型**。

- **单立绘 / 多图参考封面与周表**（默认固定 `gpt-image-2.6-sunburst` + `quality=max`）：
  `python -X utf8 scripts/render_cover.py --input 立绘.png --style-ref 参考图.jpg --prompt-file prompt.txt --output-dir $out`
  （双立绘同框可重复 `--input`，并搭配 `--image-role` 区分角色特征。）
- **局部二改、反推纯文生图与无人物底图**：
  - 局部二改传 `--edit-base 原成品.png`（只改用户点名的局部，锁死其余构图与人物特征；去文字净版另存独立文件）。
  - 脏参考图改走反推简洁人设后加 `--from-description` 纯文生图（不传 `--input`；记历史时加 `--allow-generation`）。
  - 用户明确要求无人物纯底图时加 `--no-character`（无参考图走 `generate`，有底图/风格参考走 `edit`）。
- **透明 Logo 与用户明确要求后的透明文字层**（`media.a6api.net` 实测原生支持无图 `generations` 与带参考图 `edits` 两种透明 PNG 通道，默认 `1536×1024`）：
  `python -X utf8 scripts/render_cover.py --transparent --prompt-file prompt.txt --output-dir $out`
  （如需从立绘提取配色与元素但绝不画出人物，附带 `--input 立绘.png`。）
- **并发度与超时策略**：`media.a6api.net` 上 `quality=max` 3 路及以上并发易挤占网关引发集体超时，**建议并发度 ≤ 2，3 张及以上优先 2 路分批或串行队列**（单张约 25–45s，默认 `--timeout 240`）；每个并发请求使用独立的空输出目录。
- **文件校验与按需派生**（默认仅做基础出图校验以最快直出；`qa_preview.py` 与 `crop_cover.py` 仅在用户明确要求时按需调用）：
  - 封面母版校验（`render_cover.py` 已内置此校验；直接调 `image_api.py` 时执行）：`python -X utf8 scripts/inspect_output.py $out --cover-master 交付母版.png`（纯文生无人物底图或反推人设图加 `--allow-generation`）
  - 16:9 无损裁切（用户需要 16:9 时执行）：`python -X utf8 scripts/crop_cover.py 母版.png 交付目录/横版.png`（可用 `--top` 调整纵裁位置）
  - 可选质检拼图（仅用户需要查看安全框/四底色透明对比/多图联系表时按需生成）：
    - `python -X utf8 scripts/qa_preview.py cover 交付母版.png qa_cover.png`
    - `python -X utf8 scripts/qa_preview.py transparent 交付标.png qa_logo.png`（拆层文字可加 `--recomposite 纯背景.png`）
    - `python -X utf8 scripts/qa_preview.py sheet qa_sheet.png 图1.png 图2.png --labels 方向1 方向2`

历史 T1/T2/T3 成品在 `examples/`；模型参数兼容性见[参数参考](references/provider-capability-matrix.md)，提示词写法见[提示词路由](references/prompt-router.md)。
