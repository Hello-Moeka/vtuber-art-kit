"""Submit one referenced or standalone cover/logo request to the configured Images API."""

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from inspect_output import inspect_directory, output_path, read_manifest, verify_cover_master


ROLE_STYLE_REF = (
    "style and composition reference "
    "(adopt layout, framing, typography style, and mood only; "
    "do not copy original character, text, watermark, or UI)"
)
ROLE_SCENE_REF = (
    "scene and background reference "
    "(use environment and material texture only; remove original characters, borders, and UI)"
)
ROLE_EDIT_BASE = (
    "base image for targeted revision "
    "(preserve unspecified composition, character, and layout)"
)
DEFAULT_COVER_SUFFIX = (
    "\n在同一张最终成品中完成参考人物、背景、设计和全部指定文字。"
    "按本单要求保留主体身份与姿势，移除指定元素，仅绘制文案清单内的文字。"
)


def resolve_image_api_script() -> Path | None:
    local = Path(__file__).with_name("image_api.py")
    sibling = Path(__file__).resolve().parents[2] / "openai-compatible-imagegen" / "scripts" / "image_api.py"
    home = Path.home()
    candidates: list[Path] = [local, sibling]
    if os.environ.get("CODEX_HOME"):
        candidates.append(Path(os.environ["CODEX_HOME"]).expanduser() / "skills" / "openai-compatible-imagegen" / "scripts" / "image_api.py")
    candidates.extend([
        home / ".agents" / "skills" / "openai-compatible-imagegen" / "scripts" / "image_api.py",
        home / ".codex" / "skills" / "openai-compatible-imagegen" / "scripts" / "image_api.py",
        home / ".claude" / "skills" / "openai-compatible-imagegen" / "scripts" / "image_api.py",
        home / ".gemini" / "antigravity" / "skills" / "openai-compatible-imagegen" / "scripts" / "image_api.py",
        home / ".gemini" / "config" / "plugins" / "migrated-settings" / "skills" / "openai-compatible-imagegen" / "scripts" / "image_api.py",
    ])
    seen: set[Path] = set()
    for script in candidates:
        resolved = script.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        if script.is_file() and subprocess.run(
            [sys.executable, "-B", str(script), "--check-config"], capture_output=True
        ).returncode == 0:
            return script
    return None


def parse_size(size: str) -> tuple[int, int]:
    parts = size.lower().split("x")
    if len(parts) != 2 or not all(p.isascii() and p.isdecimal() and int(p) > 0 for p in parts):
        raise ValueError(f"Expected WIDTHxHEIGHT size, got: {size}")
    return int(parts[0]), int(parts[1])


def supports_flag(script: Path, flag: str) -> bool:
    try:
        return flag in script.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", "--image", action="append", default=[], type=Path, dest="inputs")
    parser.add_argument("--image-role", action="append", default=[], dest="image_roles")
    parser.add_argument("--style-ref", action="append", default=[], type=Path, dest="style_refs")
    parser.add_argument("--scene-ref", action="append", default=[], type=Path, dest="scene_refs")
    parser.add_argument("--edit-base", action="append", default=[], type=Path, dest="edit_bases")
    parser.add_argument("--prompt")
    parser.add_argument("--prompt-file", type=Path)
    parser.add_argument("--raw-prompt", action="store_true", help="Do not append the default single-cover suffix.")
    parser.add_argument("--no-character", action="store_true", help="Allow text-only / background-only output without identity preservation.")
    parser.add_argument("--from-description", "--allow-generation", action="store_true", dest="from_description", help="Allow text-to-image generation from reverse-prompted character description without passing a noisy reference image.")
    parser.add_argument("--transparent", action="store_true", help="Request transparent RGBA PNG output via edits endpoint.")
    parser.add_argument("--model", default="gpt-image-2.6-sunburst")
    parser.add_argument("--quality", default="max")
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--retry-524", type=int, default=2)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--size", help="Master size WIDTHxHEIGHT (default 1440x1080, or 1536x1024 with --transparent).")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if bool(args.prompt) == bool(args.prompt_file):
        parser.error("Provide exactly one of --prompt or --prompt-file.")
    if args.prompt_file:
        if not args.prompt_file.is_file():
            parser.exit(1, f"Prompt file does not exist: {args.prompt_file}\n")
        base_prompt = args.prompt_file.read_text(encoding="utf-8-sig").strip()
    else:
        base_prompt = args.prompt.strip()
    if not base_prompt:
        parser.exit(1, "Prompt is empty.\n")

    size = args.size or ("1536x1024" if args.transparent else "1440x1080")
    try:
        width, height = parse_size(size)
    except ValueError as exc:
        parser.exit(1, f"{exc}\n")

    if args.image_roles and len(args.image_roles) != len(args.inputs):
        parser.error("When --image-role is provided, its count must match --input.")

    all_inputs: list[Path] = []
    all_roles: list[str] = []
    for idx, path in enumerate(args.inputs):
        all_inputs.append(path)
        if args.image_roles:
            all_roles.append(args.image_roles[idx])
        elif args.transparent:
            all_roles.append(
                "character color and motif reference only (do not draw character or background; extract palette and icon motifs)"
            )
        elif args.no_character:
            all_roles.append("design reference (do not include character)")
        elif args.edit_bases:
            all_roles.append("additional visual reference")
        elif idx == 0:
            all_roles.append("identity")
        else:
            all_roles.append("additional reference")

    for path in args.style_refs:
        all_inputs.append(path)
        all_roles.append(ROLE_STYLE_REF)
    for path in args.scene_refs:
        all_inputs.append(path)
        all_roles.append(ROLE_SCENE_REF)
    for path in args.edit_bases:
        all_inputs.append(path)
        all_roles.append(ROLE_EDIT_BASE)

    user_has_inputs = bool(all_inputs)
    if not user_has_inputs and not args.no_character and not args.transparent and not args.from_description:
        parser.error("Provide at least one --input/--edit-base/--style-ref/--scene-ref, or pass --no-character / --transparent / --from-description.")

    script = resolve_image_api_script()
    if script is None:
        parser.exit(1, "Configure the Images API for vtuber-art or openai-compatible-imagegen.\n")

    should_append_suffix = (
        bool(args.inputs)
        and not args.raw_prompt
        and not args.no_character
        and not args.transparent
        and not args.edit_bases
        and not args.from_description
    )
    final_prompt = base_prompt + (DEFAULT_COVER_SUFFIX if should_append_suffix else "")

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        mode = "edit" if user_has_inputs else "generate"

        command = [
            sys.executable,
            "-X",
            "utf8",
            "-B",
            str(script),
            "--mode",
            mode,
            "--model",
            args.model,
            "--quality",
            args.quality,
            "--size",
            size,
            "--n",
            "1",
            "--timeout",
            str(args.timeout),
            "--output-dir",
            str(args.output_dir),
        ]
        if supports_flag(script, "--retry-524"):
            command.extend(["--retry-524", str(args.retry_524)])
        if args.transparent:
            command.extend(["--background", "transparent", "--format", "png"])
        for path, role in zip(all_inputs, all_roles):
            command.extend(["--input", str(path), "--image-role", role])

        if supports_flag(script, "--prompt-file"):
            prompt_tmp = tmp_path / "prompt.txt"
            prompt_tmp.write_text(final_prompt, encoding="utf-8")
            command.extend(["--prompt-file", str(prompt_tmp)])
        else:
            command.extend(["--prompt", final_prompt])

        if args.dry_run:
            command.append("--dry-run")

        result = subprocess.run(command)
        if args.dry_run or result.returncode:
            return result.returncode

    if args.transparent:
        inspect_result, ok = inspect_directory(args.output_dir)
        if not ok:
            parser.exit(1, ", ".join(inspect_result["errors"]) + "\n")
        alpha = inspect_result["images"][0].get("alpha", {})
        if not alpha.get("has_alpha") or alpha.get("transparent_pixels", 0) <= 0:
            parser.exit(1, "Transparent output lacks transparent alpha pixels.\n")
        return 0

    manifest, errors = read_manifest(args.output_dir)
    if errors:
        parser.exit(1, ", ".join(errors) + "\n")
    master, _ = output_path(manifest["outputs"][0], args.output_dir)
    try:
        if master is None:
            raise ValueError("Missing generated master")
        verify_cover_master(
            args.output_dir,
            master,
            size,
            allow_generation=((args.no_character or args.from_description) and not user_has_inputs),
        )
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
