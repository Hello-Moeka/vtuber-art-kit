"""Offline regressions for classification, cross-project recall, and cover delivery."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from build_design_cards import ROOT, REFERENCES, RESEARCH, build


SCRIPTS = REFERENCES.parent / "scripts"


class DesignCardsTest(unittest.TestCase):
    def test_published_cards_match_notes(self):
        rows = build()
        index = (REFERENCES / "design-cards.jsonl").read_bytes()
        self.assertEqual(index, (RESEARCH / "items_503_prompts_v2.jsonl").read_bytes())
        self.assertEqual(rows, [json.loads(s) for s in index.splitlines()])
        by_id = {row["id"]: row for row in rows}
        chat = by_id["live-cover-5f336aaa6c"]
        self.assertEqual((chat["subclass"], chat["pool"]), ("L4", "F34"))
        self.assertIn("右侧人物", chat["layout"])
        self.assertEqual(by_id["live-cover-d5a65e7ad7"]["subclass"], "L1")
        self.assertEqual(by_id["weekly-schedule-c9346a183b"]["usage"], "layout-only")
        self.assertEqual(by_id["weekly-schedule-269b297202"]["usage"], "excluded")

    def test_same_character_across_projects(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            env = dict(os.environ, VTUBER_ART_HISTORY_DIR=str(root / "shared"))
            def run(directory, command, *args, mode="live-cover", character="企鹅"):
                result = subprocess.check_output(
                    [sys.executable, "-B", str(SCRIPTS / "design_cards.py"), command,
                     "--mode", mode, "--character", character, *args],
                    env=env, cwd=directory, encoding="utf-8")
                return json.loads(result)
            other = root / "next-project"
            other.mkdir()
            legacy = {"character": "企鹅", "last_layout": "右人左字"}
            (root / "history.json").write_text(json.dumps(legacy), encoding="utf-8")
            first = run(root, "pick", "--pool", "F34", "--limit", "1")
            self.assertEqual(first["recent"][0]["layout"], legacy["last_layout"])
            sample = first["candidates"][0]["id"]
            delivery = REFERENCES.parent / "examples/penguin-qiqi/T1/cover.webp"
            args = ("--delivery", str(delivery), "--layout", "右人左字", "--title-position",
                    "左中", "--palette", "粉白", "--ids", sample)
            self.assertEqual(run(root, "record", *args), run(root, "record", *args))
            second = run(other, "pick", "--pool", "F34", "--limit", "1")
            self.assertEqual(second["recent"][0]["sample_ids"], [sample])
            self.assertNotEqual(second["candidates"][0]["id"], sample)
            self.assertEqual(run(other, "pick", character="另一个角色")["recent"], [])
            self.assertEqual(run(root, "pick", mode="song-cover")["recent"], [])

    def test_crop_preserves_pixels(self):
        source = REFERENCES.parent / "examples/mintcat/T1/cover.png"
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / "wide.png"
            subprocess.run([sys.executable, "-B", str(SCRIPTS / "crop_cover.py"),
                            str(source), str(dest)], cwd=ROOT, check=True, capture_output=True)
            with Image.open(source) as master, Image.open(dest) as wide:
                self.assertEqual(wide.width * 9, wide.height * 16)
                x, y = (master.width - wide.width) // 2, (master.height - wide.height) // 2
                self.assertEqual(wide.tobytes(), master.crop((x, y, x + wide.width, y + wide.height)).tobytes())

    def test_video_master_requires_reference_edit_and_correct_aspect(self):
        with tempfile.TemporaryDirectory() as temp:
            api = Path(temp) / "api"
            api.mkdir()
            output = api / "image-1.png"
            delivery = Path(temp) / "cover.png"
            Image.new("RGB", (400, 300)).save(output)
            delivery.write_bytes(output.read_bytes())
            manifest = dict(operation="edits", input_files=["reference.png"],
                            request_parameters=dict(n=1, size="1440x1080"),
                            outputs=[dict(path=output.name)])
            def verify(expected):
                (api / "image-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
                result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "inspect_output.py"),
                                         str(api), "--cover-master", str(delivery)], capture_output=True)
                self.assertEqual(result.returncode == 0, expected, result.stdout)
            verify(True)
            manifest["operation"] = "generations"
            verify(False)
            manifest["operation"] = "edits"
            Image.new("RGB", (400, 300), "red").save(delivery)
            verify(False)
            Image.new("RGB", (400, 225)).save(output)
            delivery.write_bytes(output.read_bytes())
            verify(False)


if __name__ == "__main__":
    unittest.main()
