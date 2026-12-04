from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))

from imaginy_preview_host.imaginy_preview import main as cli_main  # noqa: E402
from imaginy_preview_host.server import PreviewHostServer, StaticAppServer  # noqa: E402
from imaginy_preview_host.supported_formats import (  # noqa: E402
    guess_mime_type,
    is_imaginy_scene_json,
    is_previewable_file,
    is_previewable_zip,
)


class SupportedFormatsTest(unittest.TestCase):
    def test_extensions_and_mimes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, expected_mime in [
                ("cube.blend", "application/x-blender"),
                ("model.glb", "model/gltf-binary"),
                ("model.fbx", "model/fbx"),
                ("part.3mf", "model/3mf"),
                ("part.gcode.3mf", "model/3mf"),
                ("scan.spz", "model/vnd.spark.spz"),
                ("print.gcode", "text/x-gcode"),
            ]:
                p = root / name
                p.write_bytes(b"test")
                self.assertTrue(is_previewable_file(p), name)
                self.assertEqual(guess_mime_type(p), expected_mime)

            txt = root / "notes.txt"
            txt.write_text("hello", encoding="utf-8")
            self.assertFalse(is_previewable_file(txt))

    def test_imaginy_json_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scene_json = root / "scene.json"
            scene_json.write_text(
                json.dumps({"kind": "imaginy-3dworld-scene", "fullScene": True, "cubes": []}),
                encoding="utf-8",
            )
            self.assertTrue(is_imaginy_scene_json(scene_json))
            self.assertTrue(is_previewable_file(scene_json))

            plain_json = root / "package.json"
            plain_json.write_text(json.dumps({"name": "not-a-scene"}), encoding="utf-8")
            self.assertFalse(is_imaginy_scene_json(plain_json))
            self.assertFalse(is_previewable_file(plain_json))

    def test_zip_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mesh_zip = root / "mesh.zip"
            with zipfile.ZipFile(mesh_zip, "w") as zf:
                zf.writestr("model.glb", b"glTF")
            self.assertTrue(is_previewable_zip(mesh_zip))
            self.assertTrue(is_previewable_file(mesh_zip))

            docs_zip = root / "docs.zip"
            with zipfile.ZipFile(docs_zip, "w") as zf:
                zf.writestr("readme.txt", b"hello")
            self.assertFalse(is_previewable_zip(docs_zip))
            self.assertFalse(is_previewable_file(docs_zip))


class ServerTest(unittest.TestCase):
    def test_host_server_iframe_meta_and_token_file_stream(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            blend_file = root / "demo.blend"
            blend_bytes = b"BLENDER-v405demo"
            blend_file.write_bytes(blend_bytes)

            server = PreviewHostServer(
                embed_url="http://127.0.0.1:4123/3dworld/embed/preview",
                file_path=blend_file,
            )
            try:
                html_body = urlopen(server.url).read().decode("utf-8")
                self.assertIn("<iframe", html_body)
                self.assertIn("http://127.0.0.1:4123/3dworld/embed/preview", html_body)

                meta = json.loads(
                    urlopen(f"{server.url}api/meta?token={server.token}").read().decode("utf-8")
                )
                self.assertTrue(meta["hasFile"])
                self.assertEqual(meta["fileName"], "demo.blend")
                self.assertEqual(meta["mimeType"], "application/x-blender")
                self.assertEqual(meta["size"], len(blend_bytes))

                streamed = urlopen(f"{server.url}api/file?token={server.token}").read()
                self.assertEqual(streamed, blend_bytes)

                with self.assertRaises(HTTPError) as ctx:
                    urlopen(f"{server.url}api/file?token=wrong")
                self.assertEqual(ctx.exception.code, 403)
            finally:
                server.stop()

    def test_host_server_fd_stream(self) -> None:
        import os

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            obj_file = root / "cube.obj"
            obj_bytes = b"v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n"
            obj_file.write_bytes(obj_bytes)
            fd = os.open(obj_file, os.O_RDONLY)

            server = PreviewHostServer(
                embed_url="http://127.0.0.1:4123/3dworld/embed/preview",
                file_path=obj_file,
                file_fd=fd,
                file_name=obj_file.name,
            )
            try:
                meta = json.loads(
                    urlopen(f"{server.url}api/meta?token={server.token}").read().decode("utf-8")
                )
                self.assertTrue(meta["hasFile"])
                self.assertEqual(meta["fileName"], "cube.obj")
                self.assertEqual(meta["mimeType"], "model/obj")
                self.assertEqual(meta["size"], len(obj_bytes))
                self.assertEqual(
                    urlopen(f"{server.url}api/file?token={server.token}").read(),
                    obj_bytes,
                )
            finally:
                server.stop()

    def test_static_app_server_clean_urls(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            embed_dir = out_dir / "3dworld" / "embed"
            embed_dir.mkdir(parents=True)
            (embed_dir / "preview.html").write_text("<html>ok</html>", encoding="utf-8")

            static_srv = StaticAppServer(out_dir)
            try:
                with urlopen(static_srv.embed_url) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertEqual(resp.headers.get("Content-Security-Policy"), "frame-ancestors *;")
                    self.assertIn("<html>ok</html>", resp.read().decode("utf-8"))
            finally:
                static_srv.stop()

    def test_cli_check_flag(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            blend = root / "scene.blend"
            blend.write_bytes(b"BLENDER")
            txt = root / "note.txt"
            txt.write_text("hi", encoding="utf-8")
            self.assertEqual(cli_main(["--check", str(blend)]), 0)
            self.assertEqual(cli_main(["--check", str(txt)]), 1)
            self.assertEqual(cli_main(["-psn_0_12345", "--check", str(blend)]), 0)


if __name__ == "__main__":
    unittest.main()
