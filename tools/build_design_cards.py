"""Build the research index and the installable skill's design cards from P1 notes."""

import json
import re
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / "research" / "408_prompt_source"
REFERENCES = ROOT / "skill_vtuber_art" / "references"
POOL_FILES = {
    "F1": "F1-ritual", "F2": "F2-stage", "F34": "F34-warmheal",
    "F5": "F5-clash", "L5b": "L5b-persona", "F6": "F6-hook",
    "S1": "S1-song", "W": "W-weekly", "G": "G-logo",
    "W2": "W2-layout", "S2": "S2-negative",
}
POOLS = {
    "L1": "F1", "L2": "F2", "L3": "F5", "L4": "F34", "L5a": "F34",
    "L5b": "L5b", "C1": "F6", "C2": "F6", "C3": "F6", "S1": "S1",
    "S2": "S2", "W1": "W", "W2": "W2", "G1": "G", "G2": "G",
    "G3": "G", "G中文宫格": "G",
}
MODE = dict(L="live-cover", C="clip-cover", S="song-cover", W="weekly-schedule", G="name-logo")
ENTRY = re.compile(r"^### ([0-9a-f]{10}) (.+)\n(- .+)", re.M)
CLASS = re.compile(r"L5[ab]|L[1-4]|[CSG][1-3]|W[12]|G中文宫格")
LABELS = {"构图": "layout", "色彩": "palette", "字体": "type", "背景": "background", "复用": "technique",
          "风险": "caution", "情绪": "mood"}


def read_observations():
    observations = {}
    for path in sorted(RESEARCH.glob("*_P1B*.md")):
        for match in ENTRY.finditer(path.read_text(encoding="utf-8-sig")):
            key, heading, body = match.groups()
            classes = CLASS.findall(heading)
            if not classes:
                raise ValueError(f"{path.name}: unrecognized class in {heading}")
            fields = {}
            for label, name in LABELS.items():
                field = re.search(r"(?:^|[。；，])" + label + r"[：:]?([^。；]+)", body)
                if field:
                    fields[name] = field[1].strip()
            # The final dated batch resolves duplicate observations (see research note 44).
            observations[key] = (classes[-1], heading, body, fields, path.name)
    return observations


def usage_for(subclass, heading, body):
    if subclass == "S2" or "慎用教程" in heading:
        return "excluded"
    if subclass == "W2":
        return "layout-only"
    if re.search(r"真人|实拍|截图|慎用擦边|慎用动物|(?<![a-z])UI(?![a-z])|点歌屏|无钩子|无字|字体无[。；]|水印|SAMPLE|占位|模板售卖页", heading + body, re.I):
        return "layout-only"
    return "design"


def build():
    samples = json.loads((ROOT / "samples/manifest.json").read_text(encoding="utf-8-sig"))
    notes = read_observations()
    keys = [r["id"].rsplit("-", 1)[1] for r in samples]
    if len(set(keys)) != len(keys) or set(keys) != notes.keys():
        raise ValueError(f"Manifest / P1 ID mismatch: {set(keys) ^ notes.keys()}")
    rows = []
    for sample, key in zip(samples, keys):
        subclass, heading, body, fields, source = notes[key]
        missing = set(LABELS.values()) - fields.keys()
        if missing or not (ROOT / sample["raw_path"]).is_file():
            raise ValueError(f"Incomplete card {key}: {missing}")
        usage = usage_for(subclass, heading, body)
        visual = "。".join(fields[k] for k in ("layout", "palette", "type", "technique")) + "。"
        rows.append(dict(id=sample["id"], source_category=sample["category"],
                         mode=MODE[subclass[0]], subclass=subclass, pool=POOLS[subclass],
                         usage=usage, source_note=source, raw_path=sample["raw_path"],
                         search_title=sample["title"], **fields,
                         p3_sec="G" if subclass.startswith("G") else subclass,
                         prompt_v2=visual if usage == "design" else "仅供研究，不作正向示例。"))
    return rows


def publish(rows):
    index = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    for path in (RESEARCH / "items_503_prompts_v2.jsonl", REFERENCES / "design-cards.jsonl"):
        path.write_text(index, encoding="utf-8")
    groups = defaultdict(list)
    for row in rows:
        groups[row["pool"]].append(row)
    for pool, filename in POOL_FILES.items():
        candidates = groups[pool]
        if pool not in {"W2", "S2"}:
            candidates = [r for r in candidates if r["usage"] == "design"]
        elif pool == "W2":
            candidates = [r for r in candidates if r["usage"] == "layout-only"]
        lines = [f"# {pool} · {len(candidates)} 张设计观察", "",
                 "由 P1 逐图记录生成。完整 ID 可回查原图。"]
        for r in candidates:
            lines.extend(["", f"### {r['id']} · {r['subclass']} · {r['usage']}",
                          f"- 构图与色彩　{r['layout']}。{r['palette']}。",
                          f"- 字形与背景　{r['type']}。{r['background']}。"])
            if r["usage"] == "design":
                lines.append(f"- 可借鉴　{r['technique']}。")
            lines.append(f"- 样本局限　{r['caution']}。")
        (REFERENCES / "pools" / f"POOL-{filename}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    cards = build()
    publish(cards)
    print(f"Built {len(cards)} traceable cards from P1.")
