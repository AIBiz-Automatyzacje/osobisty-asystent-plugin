import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Response:
    def __init__(self, content=b"", status_code=200, body=None, text=""):
        self.content = content
        self.status_code = status_code
        self._body = body or {}
        self.text = text

    def json(self):
        return self._body

    def iter_content(self, chunk_size=65536):
        yield self.content


class ImageTests(unittest.TestCase):
    def setUp(self):
        self.image = load_script("kie_image")
        self.image.KIE_API_KEY = "test-key"

    def test_generate_does_not_require_imgbb(self):
        self.image.IMGBB_API_KEY = None
        with mock.patch.object(sys, "argv", ["kie_image.py", "generate", "prompt", "out.png"]), \
             mock.patch.object(self.image, "run_generation") as run:
            self.image.main()
        run.assert_called_once()

    def test_download_renames_to_real_magic_bytes(self):
        webp = b"RIFF" + (4).to_bytes(4, "little") + b"WEBP" + b"data"
        with tempfile.TemporaryDirectory() as tmp, \
             mock.patch.object(self.image.requests, "get", return_value=Response(content=webp)):
            actual = self.image.download_image("https://example.test/x", str(Path(tmp) / "asset.png"))
            self.assertTrue(actual.endswith(".webp"))
            self.assertEqual(Path(actual).read_bytes(), webp)
            self.assertFalse((Path(tmp) / "asset.png").exists())

    def test_strict_format_mismatch_writes_nothing(self):
        jpeg = b"\xff\xd8\xff" + b"data"
        with tempfile.TemporaryDirectory() as tmp, \
             mock.patch.object(self.image.requests, "get", return_value=Response(content=jpeg)):
            target = Path(tmp) / "asset.png"
            with self.assertRaisesRegex(Exception, "Format mismatch"):
                self.image.download_image("https://example.test/x", str(target), strict_format=True)
            self.assertFalse(target.exists())

    def test_task_file_exists_before_first_poll(self):
        with tempfile.TemporaryDirectory() as tmp:
            task_file = Path(tmp) / "task.json"
            output = Path(tmp) / "out.png"

            def polling(task_id):
                state = json.loads(task_file.read_text())
                self.assertEqual(state["task_id"], "task-123")
                self.assertEqual(state["state"], "created")
                return {"resultUrls": ["https://example.test/out"]}

            with mock.patch.object(self.image, "create_task", return_value="task-123"), \
                 mock.patch.object(self.image, "poll_task", side_effect=polling), \
                 mock.patch.object(self.image, "download_image", return_value=str(output)):
                self.image.run_generation(
                    "prompt", str(output), [], "16:9", "1K", "png",
                    task_file=str(task_file), strict_format=True,
                )
            self.assertEqual(json.loads(task_file.read_text())["state"], "downloaded")

    def test_recover_never_creates_new_task(self):
        with tempfile.TemporaryDirectory() as tmp, \
             mock.patch.object(self.image, "create_task", side_effect=AssertionError("must not create")), \
             mock.patch.object(self.image, "poll_task", return_value={"resultUrls": ["https://example.test/out"]}), \
             mock.patch.object(self.image, "download_image", return_value=str(Path(tmp) / "out.png")):
            self.image.recover_image("existing-task", str(Path(tmp) / "out.png"))

    def test_ambiguous_create_response_is_not_retried(self):
        response = Response(body={"code": 200, "data": {}})
        with mock.patch.object(self.image.requests, "post", return_value=response) as post:
            with self.assertRaisesRegex(Exception, "API error"):
                self.image.create_task("prompt", [], "1:1", "1K", "png")
        post.assert_called_once()

    def test_default_model_is_nano_banana_3(self):
        with mock.patch.object(sys, "argv", ["kie_image.py", "generate", "prompt", "out.png"]), \
             mock.patch.object(self.image, "run_generation") as run:
            self.image.main()
        self.assertEqual(run.call_args.args[6], "nano-banana-3")

    def test_nano_banana_3_payload(self):
        payload = self.image.build_task_payload(
            "prompt", ["https://example.test/a.png"], "4:5", "2K", "png", "nano-banana-3",
            {"background": "transparent"},
        )
        self.assertEqual(payload["model"], "nano-banana-3")
        self.assertEqual(payload["input"], {
            "prompt": "prompt",
            "image_input": ["https://example.test/a.png"],
            "aspect_ratio": "4:5",
            "resolution": "2K",
            "output_format": "png",
            "background": "transparent",
        })

    def run_cli(self, *argv):
        """Odpal main() bez sieci, zwróć (payload, wywołania uploadu)."""
        self.image.IMGBB_API_KEY = "test"
        uploads = []

        def upload(path):
            uploads.append(Path(path).read_bytes())
            return f"https://example.test/{len(uploads)}"

        def download(url, output, strict=False):
            return output

        with mock.patch.object(sys, "argv", ["kie_image.py", *argv]), \
             mock.patch.object(self.image, "upload_to_imgbb", side_effect=upload), \
             mock.patch.object(self.image, "submit_task", return_value="task") as submit, \
             mock.patch.object(self.image, "poll_task", return_value={"resultUrls": ["u0", "u1"]}), \
             mock.patch.object(self.image, "download_image", side_effect=download):
            self.image.main()
        return submit.call_args.args[0], uploads

    def make_png(self, folder, name="in.png", size=(2720, 1530)):
        path = Path(folder) / name
        self.image.write_mask_png(str(path), size, [])
        return str(path)

    def test_format_follows_output_extension(self):
        for name, expected in (("a.png", "png"), ("a.jpg", "jpg"), ("a.webp", "webp")):
            payload, _ = self.run_cli("generate", "p", name)
            self.assertEqual(payload["input"]["output_format"], expected)
        payload, _ = self.run_cli("generate", "p", "a.webp", "--model", "nano-banana-2")
        self.assertEqual(payload["input"]["output_format"], "png")

    def test_mask_box_builds_mask_and_matches_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self.make_png(tmp)
            payload, uploads = self.run_cli("edit", "p", "o.png", "--image", src, "--mask-box", "0.05,0.1,0.25,0.2")
            mask = Path(tmp) / "mask.png"
            mask.write_bytes(uploads[1])
            self.assertEqual(self.image.read_image_size(str(mask)), (2720, 1530))
        self.assertEqual(payload["input"]["aspect_ratio"], "auto")
        self.assertEqual(payload["input"]["resolution"], "2K")
        self.assertEqual(payload["input"]["mask_url"], "https://example.test/2")

    def test_mask_pixels(self):
        import zlib
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "m.png"
            self.image.write_mask_png(str(path), (4, 3), [(1, 1, 3, 2)])
            data = path.read_bytes()
            start = data.index(b"IDAT")
            length = int.from_bytes(data[start - 4:start], "big")
            raw = zlib.decompress(data[start + 4:start + 4 + length])
        self.assertEqual(raw, b"\0\0\0\0\0" + b"\0\0\xff\xff\0" + b"\0\0\0\0\0")

    def test_bad_combinations_stop_before_upload(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self.make_png(tmp)
            for argv, message in (
                (["edit", "p", "o.png", "--image", src, "--mask-box", "0,0,1,1", "--ratio", "4:5"], "auto"),
                (["edit", "p", "o.png", "--image", src, "--mask-box", "0,0,9000,10"], "nie mieści"),
                (["edit", "p", "o.png", "--image", src, "--mask-box", "0,0,1,1", "--model", "gpt-image-2.5"], "tylko z nano-banana-3"),
                (["generate", "p", "o.png", "--resolution", "8K", "--model", "nano-banana-pro"], "tylko z nano-banana-3"),
                (["generate", "p", "o.jpg", "--background", "transparent"], "PNG albo WebP"),
                (["generate", "p", "o.png", "--video", "brak.mp4"], "Video not found"),
                (["segment", src, tmp], "--object albo --marked"),
                (["layers", src, tmp, "--layer", "a", "--layer", "b"], "od 3 do 6"),
            ):
                with self.subTest(argv=argv), self.assertRaisesRegex(Exception, message):
                    self.run_cli(*argv)

    def test_layers_and_segment_payloads(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self.make_png(tmp)
            out = str(Path(tmp) / "out")
            payload, _ = self.run_cli("layers", src, out, "--num-layers", "4")
            self.assertEqual(payload["model"], "nano-banana-3-layer-decomposition")
            self.assertEqual(payload["input"]["num_layers"], 4)
            self.assertEqual(payload["input"]["aspect_ratio"], "16:9")
            self.assertEqual(payload["input"]["resolution"], "2K")
            payload, _ = self.run_cli("segment", src, out, "--object", "Żółty kot", "--object", "pies")
            self.assertEqual(payload["input"]["objects"], ["Żółty kot", "pies"])
            self.assertEqual(payload["input"]["placement"], "original")
            payload, _ = self.run_cli("upscale", src, "big.jpg", "--resolution", "4K")
            self.assertEqual(payload["input"]["output_format"], "jpeg")
        self.assertEqual(self.image.slug("Żółty kot!"), "zolty-kot")

    def test_recover_many_results_saves_all(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "t.json"
            out = str(Path(tmp) / "out")
            state.write_text(json.dumps({"task_id": "t", "output": out, "mode": "segment", "names": ["kot"]}))
            with mock.patch.object(self.image, "poll_task", return_value={"resultUrls": ["u0"]}), \
                 mock.patch.object(self.image, "submit_task", side_effect=AssertionError("must not create")), \
                 mock.patch.object(self.image, "download_image", side_effect=lambda url, path, strict=False: path):
                self.image.recover_image(None, None, str(state))
            self.assertTrue(json.loads(state.read_text())["actual_outputs"][0].endswith("00-kot.png"))


class VideoTests(unittest.TestCase):
    def setUp(self):
        self.video = load_script("kie_video")
        self.video.KIE_API_KEY = "test-key"

    def test_image_to_video_requires_explicit_aspect(self):
        with self.assertRaisesRegex(Exception, "jawnego --aspect-ratio"):
            self.video.validate_engine_args("kling", 5, None, None, "std", False, True)

    def test_webp_is_rejected_without_ffmpeg_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fake.png"
            path.write_bytes(b"RIFF" + (4).to_bytes(4, "little") + b"WEBP" + b"data")
            with self.assertRaisesRegex(Exception, "to WebP"):
                self.video.prepare_image(str(path))

    def test_video_task_file_exists_before_poll(self):
        with tempfile.TemporaryDirectory() as tmp:
            task_file = Path(tmp) / "video-task.json"
            output = Path(tmp) / "out.mp4"

            def polling(task_id):
                state = json.loads(task_file.read_text())
                self.assertEqual(state["task_id"], "video-123")
                self.assertEqual(state["state"], "created")
                return {"resultUrls": ["https://example.test/out"]}

            with mock.patch.object(self.video, "create_video_task", return_value="video-123"), \
                 mock.patch.object(self.video, "poll_video_task", side_effect=polling), \
                 mock.patch.object(self.video, "download_result"):
                self.video.run_video_generation(
                    "kling", "prompt", str(output), [], 5, "16:9", None,
                    "std", False, str(task_file),
                )
            self.assertEqual(json.loads(task_file.read_text())["state"], "downloaded")

    def test_video_recover_never_creates_task(self):
        with tempfile.TemporaryDirectory() as tmp, \
             mock.patch.object(self.video, "create_video_task", side_effect=AssertionError("must not create")), \
             mock.patch.object(self.video, "poll_video_task", return_value={"resultUrls": ["https://example.test/out"]}), \
             mock.patch.object(self.video, "download_result"):
            self.video.recover("existing", str(Path(tmp) / "out.mp4"))

    def test_download_rejects_non_mp4(self):
        with tempfile.TemporaryDirectory() as tmp, \
             mock.patch.object(self.video.requests, "get", return_value=Response(content=b"not an mp4")):
            target = Path(tmp) / "out.mp4"
            with self.assertRaisesRegex(Exception, "not an MP4"):
                self.video.download_file("https://example.test/out", str(target))
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
