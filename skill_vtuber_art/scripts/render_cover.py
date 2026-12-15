"""Submit one complete referenced cover to the configured Images API."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

from inspect_output import output_path, read_manifest, verify_cover_master


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--size", default="1440x1080")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    local = Path(__file__).with_name("image_api.py")
    skills = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "skills"
    shared = skills / "openai-compatible-imagegen" / "scripts" / "image_api.py"
    for script in (local, shared):
        if script.is_file() and subprocess.run(
            [sys.executable, "-B", str(script), "--check-config"], capture_output=True
        ).returncode == 0:
            break
    else:
        parser.exit(1, "Configure the Images API for vtuber-art or openai-compatible-imagegen.\n")
    prompt = (args.prompt + "\n在同一张最终成品中完成参考人物、背景、设计和全部指定文字。"
              "按本单要求保留主体身份与姿势，移除指定元素，仅绘制文案清单内的文字。")
    command = [sys.executable, "-X", "utf8", "-B", str(script), "--mode", "edit", "--model", "gpt-image-2.6-sunburst",
               "--quality", "max", "--size", args.size, "--n", "1", "--image-role", "identity",
               "--input", str(args.input), "--prompt", prompt, "--output-dir", str(args.output_dir)]
    if args.dry_run:
        command.append("--dry-run")
    result = subprocess.run(command)
    if args.dry_run or result.returncode:
        return result.returncode
    manifest, errors = read_manifest(args.output_dir)
    if errors:
        parser.exit(1, ", ".join(errors) + "\n")
    master, _ = output_path(manifest["outputs"][0], args.output_dir)
    try:
        if master is None:
            raise ValueError("Missing generated master")
        verify_cover_master(args.output_dir, master, args.size)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
