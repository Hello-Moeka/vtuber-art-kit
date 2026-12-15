#!/usr/bin/env python
"""Build labeled contact sheets for visual sample review."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "samples" / "manifest.json"
OUTPUT = ROOT / "samples" / "review"
FONT_PATH = Path(r"C:\Windows\Fonts\msyh.ttc")


def font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    try:
        return ImageFont.truetype(str(FONT_PATH), size)
    except OSError:
        return ImageFont.load_default()


def build(category: str, page_size: int) -> None:
    items = [
        item
        for item in json.loads(MANIFEST.read_text(encoding="utf-8"))
        if item.get("category") == category
    ]
    items.sort(key=lambda item: int(item.get("index", 0)))
    OUTPUT.mkdir(parents=True, exist_ok=True)
    columns = 5
    tile_width = 300
    image_height = 190
    label_height = 58
    page_height = (page_size // columns) * (image_height + label_height)
    title_font = font(15)
    meta_font = font(12)

    for page_index, offset in enumerate(range(0, len(items), page_size), start=1):
        page_items = items[offset : offset + page_size]
        rows = (len(page_items) + columns - 1) // columns
        sheet = Image.new("RGB", (columns * tile_width, rows * (image_height + label_height)), "#eef2f5")
        draw = ImageDraw.Draw(sheet)
        for local_index, item in enumerate(page_items):
            x = (local_index % columns) * tile_width
            y = (local_index // columns) * (image_height + label_height)
            draw.rectangle((x, y, x + tile_width - 1, y + image_height + label_height - 1), outline="#8b9aaa")
            previews = item.get("preview_paths") or []
            preview = ROOT / (previews[0] if previews else item["raw_path"])
            try:
                with Image.open(preview) as source:
                    image = ImageOps.fit(
                        source.convert("RGB"),
                        (tile_width - 8, image_height - 8),
                        method=Image.Resampling.LANCZOS,
                    )
                sheet.paste(image, (x + 4, y + 4))
            except Exception:
                draw.rectangle((x + 4, y + 4, x + tile_width - 4, y + image_height - 4), fill="#d9dee3")
                draw.text((x + 12, y + 80), "IMAGE ERROR", fill="#9c2f26", font=title_font)
            title = (item.get("title") or "")[:34]
            author = (item.get("author") or "未知作者")[:24]
            draw.text(
                (x + 7, y + image_height + 4),
                f"{int(item.get('index', 0)):03d}  {title}",
                fill="#10253f",
                font=title_font,
            )
            draw.text(
                (x + 7, y + image_height + 27),
                f"{author} · {item.get('source_platform', '')}",
                fill="#5d6b7a",
                font=meta_font,
            )
        output = OUTPUT / f"{category}-{page_index:02d}.jpg"
        sheet.save(output, "JPEG", quality=90, optimize=True)
        print(output)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("category", choices=["live-cover", "clip-cover", "song-cover", "weekly-schedule", "name-logo"])
    parser.add_argument("--page-size", type=int, default=25)
    args = parser.parse_args()
    build(args.category, args.page_size)


if __name__ == "__main__":
    main()
