"""Offline regressions for classification, cross-project recall, and cover delivery."""

import base64
import http.server
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import unquote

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

    def test_image_api_prompt_file_and_sibling_env_fallback(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            vt_scripts = root / "vtuber-art" / "scripts"
            vt_scripts.mkdir(parents=True)
            for name in ("image_api.py", "inspect_output.py", "render_cover.py"):
                shutil.copy2(SCRIPTS / name, vt_scripts / name)
            sib = root / "openai-compatible-imagegen"
            sib.mkdir()
            (sib / ".env.local").write_text(
                "IMAGE_API_BASE_URL=https://example.invalid/v1\n"
                "IMAGE_API_KEY=sk-test-placeholder-0000\n",
                encoding="utf-8",
            )
            env = {k: v for k, v in os.environ.items() if not k.startswith("IMAGE_API_")}
            check = subprocess.run(
                [sys.executable, "-B", str(vt_scripts / "image_api.py"), "--check-config"],
                env=env,
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertTrue(json.loads(check.stdout)["ok"])

            prompt_file = root / "prompt.txt"
            prompt_file.write_text("测试中文提示词\n第二行“引号”", encoding="utf-8")
            dry = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(vt_scripts / "image_api.py"),
                    "--model",
                    "gpt-image-2.6-sunburst",
                    "--prompt-file",
                    str(prompt_file),
                    "--dry-run",
                ],
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=True,
            )
            preview = json.loads(dry.stdout)
            self.assertEqual(preview["operation"], "generations")
            self.assertGreater(preview["prompt_chars"], 5)

    def test_render_cover_dry_run_modes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            vt_scripts = root / "vtuber-art" / "scripts"
            vt_scripts.mkdir(parents=True)
            for name in ("image_api.py", "inspect_output.py", "render_cover.py"):
                shutil.copy2(SCRIPTS / name, vt_scripts / name)
            (root / "vtuber-art" / ".env.local").write_text(
                "IMAGE_API_BASE_URL=https://example.invalid/v1\n"
                "IMAGE_API_KEY=sk-test-placeholder-0000\n",
                encoding="utf-8",
            )
            char_img = root / "char.png"
            ref_img = root / "ref.png"
            Image.new("RGBA", (200, 200), (255, 0, 0, 255)).save(char_img)
            Image.new("RGB", (200, 200), (0, 255, 0)).save(ref_img)
            prompt_file = root / "p.txt"
            prompt_file.write_text("主标题：测试封面", encoding="utf-8")
            env = {k: v for k, v in os.environ.items() if not k.startswith("IMAGE_API_")}

            def run_dry(*args):
                res = subprocess.run(
                    [sys.executable, "-B", str(vt_scripts / "render_cover.py"), *args, "--output-dir", str(root / "out"), "--dry-run"],
                    env=env,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    check=True,
                )
                return json.loads(res.stdout)

            multi = run_dry("--input", str(char_img), "--style-ref", str(ref_img), "--prompt-file", str(prompt_file))
            self.assertEqual(multi["operation"], "edits")
            self.assertEqual(len(multi["input_files"]), 2)
            self.assertEqual(multi["parameters"]["size"], "1440x1080")

            gen_bg = run_dry("--no-character", "--prompt-file", str(prompt_file))
            self.assertEqual(gen_bg["operation"], "generations")
            self.assertEqual(gen_bg["input_files"], [])

            trans = run_dry("--transparent", "--prompt-file", str(prompt_file))
            self.assertEqual(trans["operation"], "generations")
            self.assertEqual(trans["parameters"]["background"], "transparent")
            self.assertEqual(trans["parameters"]["output_format"], "png")
            self.assertEqual(trans["parameters"]["size"], "1536x1024")
            self.assertEqual(trans["input_files"], [])

            trans_edit = run_dry("--transparent", "--input", str(char_img), "--prompt-file", str(prompt_file))
            self.assertEqual(trans_edit["operation"], "edits")
            self.assertEqual(len(trans_edit["input_files"]), 1)

    def test_image_api_retry_on_524_only(self):
        buf = io.BytesIO()
        Image.new("RGBA", (2, 2), (255, 0, 0, 0)).save(buf, format="PNG")
        png_b64 = base64.b64encode(buf.getvalue()).decode("ascii")

        state = {"calls": 0, "mode": "524_then_ok"}

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                return

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                _ = self.rfile.read(length)
                state["calls"] += 1
                if state["mode"] == "524_then_ok" and state["calls"] <= 2:
                    self.send_response(524)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(b'{"error":{"message":"gateway timeout"}}')
                    return
                if state["mode"] == "403_fail":
                    self.send_response(403)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(b'{"error":{"message":"insufficient quota"}}')
                    return
                payload = json.dumps({"data": [{"b64_json": png_b64}]}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(payload)

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                env = {k: v for k, v in os.environ.items() if not k.startswith("IMAGE_API_")}
                env["IMAGE_API_BASE_URL"] = f"http://127.0.0.1:{port}/v1"
                env["IMAGE_API_KEY"] = "sk-test-placeholder-0000"

                out_ok = root / "out_ok"
                res_ok = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        str(SCRIPTS / "image_api.py"),
                        "--model",
                        "gpt-image-2.6-sunburst",
                        "--prompt",
                        "test retry",
                        "--retry-524",
                        "2",
                        "--retry-524-delay",
                        "0.05",
                        "--output-dir",
                        str(out_ok),
                    ],
                    env=env,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    check=True,
                )
                manifest = json.loads(res_ok.stdout)
                self.assertEqual(state["calls"], 3)
                self.assertEqual(manifest["retry_524_attempts"], 2)
                self.assertTrue((out_ok / "image-1.png").is_file())

                state["calls"] = 0
                state["mode"] = "403_fail"
                out_fail = root / "out_fail"
                res_fail = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        str(SCRIPTS / "image_api.py"),
                        "--model",
                        "gpt-image-2.6-sunburst",
                        "--prompt",
                        "test 403",
                        "--retry-524",
                        "2",
                        "--retry-524-delay",
                        "0.05",
                        "--output-dir",
                        str(out_fail),
                    ],
                    env=env,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                )
                self.assertNotEqual(res_fail.returncode, 0)
                self.assertEqual(state["calls"], 1)
                self.assertIn("HTTP 403", res_fail.stderr)
        finally:
            server.shutdown()
            server.server_close()

    def test_inspect_output_alpha_and_aspect_tolerance(self):
        with tempfile.TemporaryDirectory() as temp:
            api = Path(temp) / "api"
            api.mkdir()
            output = api / "image-1.png"
            delivery = Path(temp) / "cover.png"

            rgba = Image.new("RGBA", (1448, 1086), (0, 0, 0, 0))
            for y in range(200, 800):
                for x in range(300, 1100):
                    rgba.putpixel((x, y), (255, 120, 180, 255))
            rgba.save(output)
            delivery.write_bytes(output.read_bytes())
            manifest = dict(
                operation="edits",
                input_files=["ref.png"],
                request_parameters=dict(n=1, size="1440x1080"),
                outputs=[dict(path=output.name)],
            )
            (api / "image-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

            res = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS / "inspect_output.py"), str(api), "--cover-master", str(delivery)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=True,
            )
            data = json.loads(res.stdout)
            alpha = data["images"][0]["alpha"]
            self.assertTrue(alpha["has_alpha"])
            self.assertGreater(alpha["transparent_pixels"], 0)
            self.assertEqual(alpha["content_bbox"], [300, 200, 1100, 800])

            manifest["operation"] = "generations"
            manifest["input_files"] = []
            (api / "image-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            fail = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS / "inspect_output.py"), str(api), "--cover-master", str(delivery)],
                capture_output=True,
            )
            self.assertNotEqual(fail.returncode, 0)
            ok_gen = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS / "inspect_output.py"), str(api), "--cover-master", str(delivery), "--allow-generation"],
                capture_output=True,
            )
            self.assertEqual(ok_gen.returncode, 0)

            # Verify 1445x1088 matches 1440x1080 under 1.5% relative tolerance, while 16:9 fails.
            aligned = Image.new("RGB", (1445, 1088), (10, 20, 30))
            aligned.save(output)
            delivery.write_bytes(output.read_bytes())
            ok_aligned = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS / "inspect_output.py"), str(api), "--cover-master", str(delivery), "--allow-generation"],
                capture_output=True,
            )
            self.assertEqual(ok_aligned.returncode, 0, ok_aligned.stdout)

            wide = Image.new("RGB", (400, 225), (10, 20, 30))
            wide.save(output)
            delivery.write_bytes(output.read_bytes())
            bad_ratio = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS / "inspect_output.py"), str(api), "--cover-master", str(delivery), "--allow-generation"],
                capture_output=True,
            )
            self.assertNotEqual(bad_ratio.returncode, 0)

    def test_image_api_agents_home_env_fallback(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fake_home = root / "home"
            vt_scripts = root / "vtuber-art" / "scripts"
            vt_scripts.mkdir(parents=True)
            for name in ("image_api.py", "inspect_output.py", "render_cover.py"):
                shutil.copy2(SCRIPTS / name, vt_scripts / name)
            agents_skill = fake_home / ".agents" / "skills" / "openai-compatible-imagegen"
            (agents_skill / "scripts").mkdir(parents=True)
            shutil.copy2(SCRIPTS / "image_api.py", agents_skill / "scripts" / "image_api.py")
            (agents_skill / ".env.local").write_text(
                "IMAGE_API_BASE_URL=https://example.invalid/v1\n"
                "IMAGE_API_KEY=sk-test-placeholder-0000\n",
                encoding="utf-8",
            )
            env = {
                k: v for k, v in os.environ.items()
                if not k.startswith("IMAGE_API_") and k not in {"CODEX_HOME", "HOME", "USERPROFILE"}
            }
            env["HOME"] = str(fake_home)
            env["USERPROFILE"] = str(fake_home)
            check = subprocess.run(
                [sys.executable, "-B", str(vt_scripts / "image_api.py"), "--check-config"],
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=True,
            )
            self.assertTrue(json.loads(check.stdout)["ok"])
            resolved = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-c",
                    f"import sys; sys.path.insert(0, r'{vt_scripts}'); import render_cover; print(render_cover.resolve_image_api_script())",
                ],
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=True,
            )
            self.assertTrue(resolved.stdout.strip().endswith("image_api.py"))

    def test_image_api_keeps_first_on_extra_n1_output(self):
        buf = io.BytesIO()
        Image.new("RGB", (4, 3), (80, 120, 200)).save(buf, format="PNG")
        png_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        state = {"count": 2}

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                return

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                _ = self.rfile.read(length)
                data = [{"b64_json": png_b64} for _ in range(state["count"])]
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"data": data}).encode("utf-8"))

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                env = {k: v for k, v in os.environ.items() if not k.startswith("IMAGE_API_")}
                env["IMAGE_API_BASE_URL"] = f"http://127.0.0.1:{port}/v1"
                env["IMAGE_API_KEY"] = "sk-test-placeholder-0000"

                out_extra = root / "out_extra"
                res_extra = subprocess.run(
                    [
                        sys.executable, "-B", str(SCRIPTS / "image_api.py"),
                        "--model", "gpt-image-2.6-sunburst",
                        "--prompt", "test extra output",
                        "--n", "1",
                        "--output-dir", str(out_extra),
                    ],
                    env=env, capture_output=True, text=True, encoding="utf-8", check=True,
                )
                manifest = json.loads(res_extra.stdout)
                self.assertEqual(manifest["provider_returned_count"], 2)
                self.assertEqual(len(manifest["outputs"]), 1)
                self.assertTrue((out_extra / "image-1.png").is_file())
                self.assertFalse((out_extra / "image-2.png").exists())
                self.assertIn("Warning: provider returned 2 image(s)", res_extra.stderr)

                state["count"] = 1
                out_short = root / "out_short"
                res_short = subprocess.run(
                    [
                        sys.executable, "-B", str(SCRIPTS / "image_api.py"),
                        "--model", "gpt-image-2.6-sunburst",
                        "--prompt", "test short output",
                        "--n", "2",
                        "--output-dir", str(out_short),
                    ],
                    env=env, capture_output=True, text=True, encoding="utf-8",
                )
                self.assertNotEqual(res_short.returncode, 0)
                self.assertIn("returned 1 image(s)", res_short.stderr)
        finally:
            server.shutdown()
            server.server_close()

    def test_render_cover_from_description_and_design_cards_query_alias(self):
        buf = io.BytesIO()
        Image.new("RGB", (1448, 1086), (120, 180, 220)).save(buf, format="PNG")
        png_b64 = base64.b64encode(buf.getvalue()).decode("ascii")

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                return

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                _ = self.rfile.read(length)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"data": [{"b64_json": png_b64}]}).encode("utf-8"))

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                prompt_file = root / "p.txt"
                prompt_file.write_text("干净人设纯文生图歌切封面", encoding="utf-8")
                env = {
                    k: v for k, v in os.environ.items()
                    if not k.startswith("IMAGE_API_") and k != "VTUBER_ART_HISTORY_DIR"
                }
                env["IMAGE_API_BASE_URL"] = f"http://127.0.0.1:{port}/v1"
                env["IMAGE_API_KEY"] = "sk-test-placeholder-0000"
                env["VTUBER_ART_HISTORY_DIR"] = str(root / "history")

                dry = subprocess.run(
                    [
                        sys.executable, "-B", str(SCRIPTS / "render_cover.py"),
                        "--from-description", "--prompt-file", str(prompt_file),
                        "--output-dir", str(root / "dry"), "--dry-run",
                    ],
                    env=env, capture_output=True, text=True, encoding="utf-8", check=True,
                )
                preview = json.loads(dry.stdout)
                self.assertEqual(preview["operation"], "generations")
                self.assertEqual(preview["input_files"], [])
                self.assertEqual(preview["timeout_seconds"], 240)

                out_gen = root / "out_gen"
                subprocess.run(
                    [
                        sys.executable, "-B", str(SCRIPTS / "render_cover.py"),
                        "--from-description", "--prompt-file", str(prompt_file),
                        "--output-dir", str(out_gen),
                    ],
                    env=env, capture_output=True, text=True, encoding="utf-8", check=True,
                )
                self.assertTrue((out_gen / "image-1.png").is_file())

                pick_res = subprocess.run(
                    [
                        sys.executable, "-B", str(SCRIPTS / "design_cards.py"),
                        "pick", "--character", "test-char", "--mode", "song-cover",
                        "--query", "甜美", "--limit", "2",
                    ],
                    env=env, capture_output=True, text=True, encoding="utf-8", check=True,
                )
                self.assertIn("candidates", json.loads(pick_res.stdout))

                rec_fail = subprocess.run(
                    [
                        sys.executable, "-B", str(SCRIPTS / "design_cards.py"),
                        "record", "--character", "test-char", "--mode", "song-cover",
                        "--delivery", str(out_gen / "image-1.png"),
                        "--layout", "居中近景", "--title-position", "左侧", "--palette", "晴空蓝白",
                    ],
                    env=env, capture_output=True, text=True, encoding="utf-8",
                )
                self.assertNotEqual(rec_fail.returncode, 0)

                rec_ok = subprocess.run(
                    [
                        sys.executable, "-B", str(SCRIPTS / "design_cards.py"),
                        "record", "--character", "test-char", "--mode", "song-cover",
                        "--delivery", str(out_gen / "image-1.png"), "--allow-generation",
                        "--layout", "居中近景", "--title-position", "左侧", "--palette", "晴空蓝白",
                    ],
                    env=env, capture_output=True, text=True, encoding="utf-8", check=True,
                )
                self.assertEqual(json.loads(rec_ok.stdout)["mode"], "song-cover")
        finally:
            server.shutdown()
            server.server_close()

    def test_qa_preview_modes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            cover = root / "cover.png"
            logo = root / "logo.png"
            bg = root / "bg.png"
            Image.new("RGB", (1448, 1086), (120, 180, 230)).save(cover)
            Image.new("RGB", (1448, 1086), (40, 50, 70)).save(bg)
            logo_img = Image.new("RGBA", (600, 400), (0, 0, 0, 0))
            for y in range(60, 340):
                for x in range(80, 520):
                    logo_img.putpixel((x, y), (255, 220, 240, 255))
            logo_img.save(logo)

            out_cover = root / "qa_cover.png"
            r1 = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS / "qa_preview.py"), "cover", str(cover), str(out_cover)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=True,
            )
            self.assertTrue(json.loads(r1.stdout)["is_4_3"])
            self.assertTrue(out_cover.is_file())

            out_logo = root / "qa_logo.png"
            r2 = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS / "qa_preview.py"), "transparent", str(logo), str(out_logo), "--recomposite", str(bg)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=True,
            )
            info2 = json.loads(r2.stdout)
            self.assertTrue(info2["has_alpha"])
            self.assertEqual(info2["touching_edges"], [])
            self.assertTrue(out_logo.is_file())

            out_sheet = root / "qa_sheet.png"
            r3 = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS / "qa_preview.py"), "sheet", str(out_sheet), str(cover), str(bg), "--labels", "方向1", "方向2"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=True,
            )
            self.assertEqual(json.loads(r3.stdout)["count"], 2)
            self.assertTrue(out_sheet.is_file())

    def test_no_broken_markdown_links(self):
        skill_root = REFERENCES.parent
        link_re = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
        broken = []
        for md in skill_root.rglob("*.md"):
            text = md.read_text(encoding="utf-8")
            for raw_target in link_re.findall(text):
                target = raw_target.strip().split()[0]
                if not target or target.startswith(("http://", "https://", "#", "mailto:")):
                    continue
                rel = unquote(target.split("#", 1)[0])
                if not rel:
                    continue
                resolved = (md.parent / rel).resolve()
                if not resolved.exists():
                    broken.append(f"{md.relative_to(skill_root)} -> {raw_target}")
        self.assertEqual(broken, [], f"Broken markdown links found: {broken}")


if __name__ == "__main__":
    unittest.main()
