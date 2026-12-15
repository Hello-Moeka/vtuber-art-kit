#!/usr/bin/env python3
"""Generate visual QA preview sheets for VTuber covers, transparent assets, and comparisons."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont


FONT_CANDIDATES = (
    Path(r"C:\Windows\Fonts\msyhbd.ttc"),
    Path(r"C:\Windows\Fonts\msyh.ttc"),
    Path(r"C:\Windows\Fonts\simhei.ttf"),
    Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"),
    Path("/System/Library/Fonts/PingFang.ttc"),
)


def load_font(size: int = 20) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    for candidate in FONT_CANDIDATES:
        if candidate.is_file():
            try:
                return ImageFont.truetype(str(candidate), size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def make_checker(width: int, height: int, c1: tuple[int, int, int], c2: tuple[int, int, int], cell: int = 20) -> Image.Image:
    tile = Image.new("RGBA", (cell * 2, cell * 2), c1 + (255,))
    draw = ImageDraw.Draw(tile)
    draw.rectangle((cell, 0, cell * 2 - 1, cell - 1), fill=c2 + (255,))
    draw.rectangle((0, cell, cell - 1, cell * 2 - 1), fill=c2 + (255,))
    bg = Image.new("RGBA", (width, height))
    for y in range(0, height, cell * 2):
        for x in range(0, width, cell * 2):
            bg.paste(tile, (x, y))
    return bg


def fit_rgba(image: Image.Image, box_w: int, box_h: int, pad: int = 16) -> Image.Image:
    avail_w = max(1, box_w - pad * 2)
    avail_h = max(1, box_h - pad * 2)
    scale = min(avail_w / image.width, avail_h / image.height)
    new_w = max(1, int(round(image.width * scale)))
    new_h = max(1, int(round(image.height * scale)))
    return image.resize((new_w, new_h), Image.Resampling.LANCZOS)


def draw_badge(canvas: Image.Image, text: str, font: ImageFont.ImageFont | ImageFont.FreeTypeFont, pos: tuple[int, int] = (12, 10)) -> None:
    draw = ImageDraw.Draw(canvas)
    bbox = draw.textbbox(pos, text, font=font)
    pad = 6
    rect = (bbox[0] - pad, bbox[1] - pad + 2, bbox[2] + pad, bbox[3] + pad)
    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(overlay).rounded_rectangle(rect, radius=6, fill=(15, 18, 26, 205))
    canvas.alpha_composite(overlay)
    ImageDraw.Draw(canvas).text(pos, text, fill=(248, 250, 252, 255), font=font)


def run_cover_qa(args: argparse.Namespace) -> dict[str, Any]:
    font = load_font(18)
    small_font = load_font(14)
    with Image.open(args.image) as src:
        master = src.convert("RGBA")
    w, h = master.size
    is_4_3 = abs(w * 3 - h * 4) <= 6

    target_h = 720
    left_w = max(1, int(round(w * (target_h / h))))
    left_panel = master.resize((left_w, target_h), Image.Resampling.LANCZOS)
    draw_left = ImageDraw.Draw(left_panel)

    crop_bounds: list[int] | None = None
    wide_crop: Image.Image | None = None
    if is_4_3:
        unit = w // 16
        crop_w, crop_h = 16 * unit, 9 * unit
        crop_left = (w - crop_w) // 2
        crop_top = (h - crop_h) // 2 if args.top is None else args.top
        if not 0 <= crop_top <= h - crop_h:
            raise ValueError(f"--top must be between 0 and {h - crop_h}")
        crop_bounds = [crop_left, crop_top, crop_left + crop_w, crop_top + crop_h]
        wide_crop = master.crop(tuple(crop_bounds))

        sx = left_w / w
        sy = target_h / h
        rx0, ry0 = int(round(crop_left * sx)), int(round(crop_top * sy))
        rx1, ry1 = int(round((crop_left + crop_w) * sx)), int(round((crop_top + crop_h) * sy))
        draw_left.rectangle((rx0, ry0, rx1 - 1, ry1 - 1), outline=(239, 68, 68, 255), width=3)

    # Bilibili bottom-right duration badge safe zone (approx 16% width x 11% height)
    bw, bh = max(48, int(left_w * 0.16)), max(22, int(target_h * 0.11))
    bx0, by0 = left_w - bw - int(left_w * 0.025), target_h - bh - int(target_h * 0.03)
    draw_left.rectangle((bx0, by0, bx0 + bw, by0 + bh), outline=(250, 204, 21, 255), width=2)
    draw_badge(left_panel, f"Master {w}x{h} (Red=16:9 Safe / Yellow=Duration)", font)

    right_w = 560
    pad = 24
    canvas = Image.new("RGBA", (left_w + right_w + pad * 3, target_h + pad * 2), (22, 24, 30, 255))
    canvas.alpha_composite(left_panel, (pad, pad))

    rx = left_w + pad * 2
    ry = pad
    if wide_crop is not None:
        wide_h = int(round(right_w * 9 / 16))
        wide_preview = wide_crop.resize((right_w, wide_h), Image.Resampling.LANCZOS)
        draw_badge(wide_preview, "16:9 Wide Crop Preview", font)
        canvas.alpha_composite(wide_preview, (rx, ry))
        ry += wide_h + 24

    mobile_w = 320
    mobile_h = max(1, int(round(mobile_w * (h / w))))
    if ry + mobile_h > target_h + pad:
        mobile_h = max(80, target_h + pad - ry)
        mobile_w = max(120, int(round(mobile_h * (w / h))))
    mobile = master.resize((mobile_w, mobile_h), Image.Resampling.LANCZOS)
    mdraw = ImageDraw.Draw(mobile)
    tag_w, tag_h = 56, 22
    mdraw.rounded_rectangle(
        (mobile_w - tag_w - 8, mobile_h - tag_h - 8, mobile_w - 8, mobile_h - 8),
        radius=4,
        fill=(0, 0, 0, 185),
    )
    mdraw.text((mobile_w - tag_w + 2, mobile_h - tag_h - 5), "12:34", fill=(255, 255, 255, 255), font=small_font)
    draw_badge(mobile, f"Mobile Feed ({mobile_w}px)", small_font)
    canvas.alpha_composite(mobile, (rx, ry))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(args.output, format="PNG")
    return {
        "mode": "cover",
        "input": str(args.image.resolve()),
        "output": str(args.output.resolve()),
        "width": w,
        "height": h,
        "is_4_3": is_4_3,
        "crop_16_9_bounds": crop_bounds,
    }


def run_transparent_qa(args: argparse.Namespace) -> dict[str, Any]:
    font = load_font(18)
    with Image.open(args.image) as src:
        rgba = src.convert("RGBA")
        has_alpha = src.mode in {"RGBA", "LA", "PA"} or "transparency" in src.info

    w, h = rgba.size
    alpha = rgba.getchannel("A")
    hist = alpha.histogram()
    total = w * h or 1
    transparent_ratio = round(hist[0] / total, 4)
    semi_ratio = round(sum(hist[1:241]) / total, 4)
    opaque_ratio = round(sum(hist[241:]) / total, 4)
    a_min, a_max = alpha.getextrema()
    bbox = alpha.getbbox()

    touching: list[str] = []
    fill_ratio = 0.0
    if bbox is not None:
        x0, y0, x1, y1 = bbox
        fill_ratio = round(((x1 - x0) * (y1 - y0)) / total, 4)
        if x0 <= 2:
            touching.append("left")
        if y0 <= 2:
            touching.append("top")
        if x1 >= w - 2:
            touching.append("right")
        if y1 >= h - 2:
            touching.append("bottom")

    warnings_list: list[str] = []
    if not has_alpha or hist[0] == 0:
        warnings_list.append("missing_transparent_pixels")
    if semi_ratio > 0.15:
        warnings_list.append("high_semi_transparent_halo_risk")
    if touching:
        warnings_list.append("content_touches_edge:" + ",".join(touching))

    cell_w, cell_h = 520, 360
    thumb_col_w = 240
    recomp_img: Image.Image | None = None
    if args.recomposite is not None:
        with Image.open(args.recomposite) as bg:
            recomp_img = bg.convert("RGBA").resize((w, h), Image.Resampling.LANCZOS)
            recomp_img.alpha_composite(rgba)

    total_w = cell_w * 2 + thumb_col_w + (cell_w if recomp_img is not None else 0)
    total_h = cell_h * 2
    sheet = Image.new("RGBA", (total_w, total_h), (24, 26, 32, 255))

    panels = [
        ("Dark Checker", make_checker(cell_w, cell_h, (31, 33, 40), (44, 48, 58)), (0, 0)),
        ("Light Checker", make_checker(cell_w, cell_h, (229, 231, 235), (255, 255, 255)), (cell_w, 0)),
        ("Solid Dark", Image.new("RGBA", (cell_w, cell_h), (17, 19, 23, 255)), (0, cell_h)),
        ("Solid White", Image.new("RGBA", (cell_w, cell_h), (255, 255, 255, 255)), (cell_w, cell_h)),
    ]
    fitted = fit_rgba(rgba, cell_w, cell_h, pad=20)
    fx = (cell_w - fitted.width) // 2
    fy = (cell_h - fitted.height) // 2
    for label, bg, pos in panels:
        bg.alpha_composite(fitted, (fx, fy))
        draw_badge(bg, label, font)
        sheet.alpha_composite(bg, pos)

    # Small corner-badge size thumbnails (160px wide) on dark and white
    tx = cell_w * 2
    for idx, (label, color) in enumerate((("Small 160px Dark", (17, 19, 23, 255)), ("Small 160px White", (255, 255, 255, 255)))):
        box = Image.new("RGBA", (thumb_col_w, cell_h), color)
        sm = fit_rgba(rgba, 160, 160, pad=0)
        box.alpha_composite(sm, ((thumb_col_w - sm.width) // 2, (cell_h - sm.height) // 2))
        draw_badge(box, label, font)
        sheet.alpha_composite(box, (tx, idx * cell_h))

    if recomp_img is not None:
        rx = cell_w * 2 + thumb_col_w
        recomp_fit = fit_rgba(recomp_img, cell_w, total_h, pad=20)
        rbox = Image.new("RGBA", (cell_w, total_h), (17, 19, 23, 255))
        rbox.alpha_composite(recomp_fit, ((cell_w - recomp_fit.width) // 2, (total_h - recomp_fit.height) // 2))
        draw_badge(rbox, "Recomposited on Background", font)
        sheet.alpha_composite(rbox, (rx, 0))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    sheet.convert("RGB").save(args.output, format="PNG")
    return {
        "mode": "transparent",
        "input": str(args.image.resolve()),
        "output": str(args.output.resolve()),
        "width": w,
        "height": h,
        "has_alpha": has_alpha,
        "alpha_min": int(a_min),
        "alpha_max": int(a_max),
        "transparent_ratio": transparent_ratio,
        "semi_transparent_ratio": semi_ratio,
        "opaque_ratio": opaque_ratio,
        "content_bbox": list(bbox) if bbox is not None else None,
        "content_fill_ratio": fill_ratio,
        "touching_edges": touching,
        "warnings": warnings_list,
    }


def run_sheet_qa(args: argparse.Namespace) -> dict[str, Any]:
    if not args.images:
        raise ValueError("Provide at least one image for contact sheet")
    font = load_font(20)
    cols = max(1, args.cols)
    thumb_w = max(120, args.thumb_width)
    header_h = 38
    gap = 16

    cells: list[Image.Image] = []
    max_cell_h = 0
    for idx, img_path in enumerate(args.images):
        label = args.labels[idx] if args.labels and idx < len(args.labels) else img_path.stem
        with Image.open(img_path) as src:
            rgb = src.convert("RGBA")
        thumb_h = max(1, int(round(rgb.height * (thumb_w / rgb.width))))
        resized = rgb.resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        cell = Image.new("RGBA", (thumb_w, header_h + thumb_h), (30, 34, 42, 255))
        ImageDraw.Draw(cell).text((12, 8), label, fill=(248, 250, 252, 255), font=font)
        cell.alpha_composite(resized, (0, header_h))
        cells.append(cell)
        max_cell_h = max(max_cell_h, cell.height)

    rows = math.ceil(len(cells) / cols)
    sheet_w = cols * thumb_w + (cols + 1) * gap
    sheet_h = rows * max_cell_h + (rows + 1) * gap
    sheet = Image.new("RGBA", (sheet_w, sheet_h), (18, 20, 26, 255))
    for idx, cell in enumerate(cells):
        r, c = divmod(idx, cols)
        x = gap + c * (thumb_w + gap)
        y = gap + r * (max_cell_h + gap)
        sheet.alpha_composite(cell, (x, y))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    sheet.convert("RGB").save(args.output, format="PNG")
    return {
        "mode": "sheet",
        "count": len(cells),
        "cols": cols,
        "output": str(args.output.resolve()),
        "width": sheet_w,
        "height": sheet_h,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_cover = sub.add_parser("cover", help="Render 16:9 safe frame + mobile thumbnail QA image")
    p_cover.add_argument("image", type=Path)
    p_cover.add_argument("output", type=Path)
    p_cover.add_argument("--top", type=int, help="Optional 16:9 crop top row")

    p_trans = sub.add_parser("transparent", help="Render 4-background + small-size transparent QA sheet")
    p_trans.add_argument("image", type=Path)
    p_trans.add_argument("output", type=Path)
    p_trans.add_argument("--recomposite", type=Path, help="Optional background image to verify compositing")

    p_sheet = sub.add_parser("sheet", help="Render multi-image labeled comparison sheet")
    p_sheet.add_argument("output", type=Path)
    p_sheet.add_argument("images", nargs="+", type=Path)
    p_sheet.add_argument("--labels", nargs="*")
    p_sheet.add_argument("--cols", type=int, default=2)
    p_sheet.add_argument("--thumb-width", type=int, default=640)

    args = parser.parse_args(argv)
    try:
        if args.command == "cover":
            result = run_cover_qa(args)
        elif args.command == "transparent":
            result = run_transparent_qa(args)
        else:
            result = run_sheet_qa(args)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
