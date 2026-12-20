# 检索与角色历史

在 Skill 目录运行脚本。character 用同一主播的稳定 ID，有 UID 时优先用 UID。mode 选对应模式名。[主题与池对应表](pools/POOL-MAP匹配规则.md)

```powershell
python scripts/design_cards.py pick --character mint-cat --mode live-cover --pool F34 --terms 杂谈 近景
```

返回该角色同类最近三次交付及设计卡候选。可去掉 pool 宽搜，或加 `--subclass C2` 等参数缩小范围。关键词用分开的短词（`--query` 与 `--terms` 等价）。有查询词而 matched_terms 为空时，该卡仅补充同类构图；可换词，例如用“夜”“暗底”“星”查找星光夜景。优先选与本次内容相关、在人物位置或文字阅读顺序上能互补的卡。候选不足可以只用一张，或自行设计。原作标题、人物、数字与例句不进入本次文字清单。只转述选中方向真正采用的视觉做法。

三方向提案时，先考虑人物与标题的面积关系、视线走向、标题层级，再考虑色彩和装饰。若要保持系列模板，保留用户指定的统一元素。对照 recent 中实际成品的 layout、title_position、palette、sample_ids，检查差异是否只剩换色。展示给用户时直接描述可看到的画面。

交付验收后，记实际采用的值。切片和歌切仅登记直出的母版；若母版已复制到交付目录，record 加 `--api-dir 原始API目录`。明确另定母版尺寸时带同值 `--request-size`；若该切片/歌切母版走反推人设纯文生图路线（`render_cover.py --from-description`）生成，需附带 `--allow-generation`。例如命令中的路径与 ID 应换成本次成品和选用卡；独立创作可以省略 ids。

```powershell
python scripts/design_cards.py record --character mint-cat --mode live-cover --delivery 成品.png --layout 人物居左半身 --title-position 右上两行 --palette 薄荷与墨黑 --ids live-cover-5f336aaa6c
```

历史按主播、模式及成品内容摘要存储。默认目录为用户目录下的 `.codex/vtuber-art-history`，可用 `VTUBER_ART_HISTORY_DIR` 指向各项目共用的可写目录。首次使用若有旧角色记录，`pick --legacy-history 旧目录/history.json` 会在没有新记录时读取同名角色的旧版式提示；从旧角色目录运行也会识别其中的 history.json。不可把缺失的旧样本 ID 当作已知。
