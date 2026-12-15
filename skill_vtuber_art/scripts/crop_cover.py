"""Derive one lossless 16:9 PNG from the delivered 4:3 master."""

import argparse
from pathlib import Path

from PIL import Image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("master", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--top", type=int, help="First retained row; defaults to a centered crop.")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".png":
        parser.error("Use a new .png output file")
    with Image.open(args.master) as image:
        width, height = image.size
        if abs(width * 3 - height * 4) > 4:
            parser.error("Expected a 4:3 master")
        unit = width // 16
        if unit == 0:
            parser.error("Image is too small")
        crop_width, crop_height = 16 * unit, 9 * unit
        left = (width - crop_width) // 2
        top = (height - crop_height) // 2 if args.top is None else args.top
        if not 0 <= top <= height - crop_height:
            parser.error(f"--top must be between 0 and {height - crop_height}")
        bounds = (left, top, left + crop_width, top + crop_height)
        with image.crop(bounds) as crop, args.output.open("xb") as output:
            crop.save(output, format="PNG")
    print(f"{crop_width}x{crop_height}, retained bounds {bounds}")


if __name__ == "__main__":
    main()
