import io
import os
import re
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from imageio_ffmpeg import get_ffmpeg_exe
from PIL import Image

from photoselect.scanner import scan
from photoselect.server import create_app
from photoselect.session import Session


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.dest = self.root / "selected_photos"

    def image(self, name="1.jpg"):
        path = self.root / name
        Image.new("RGB", (10, 20), "green").save(path)
        return path

    def client(self):
        app = create_app(self.root)
        app.config["SERVER_NAME"] = "127.0.0.1"
        client = app.test_client()
        page = client.get("/").text
        token = re.search('data-token="([^"]+)"', page)[1]
        client.environ_base["HTTP_X_PHOTOSELECT"] = token
        return client

    def test_scan(self):
        for name in ["p10.JPG", "p2.jpg", "P2.bmp", "p01.png", "ignore.txt"]:
            (self.root / name).touch()
        self.dest.mkdir()
        (self.dest / "1.jpg").touch()
        (self.root / "folder.jpg").mkdir()
        self.assertEqual(scan(self.root), ["p01.png", "P2.bmp", "p2.jpg", "p10.JPG"])

    def test_empty_and_paths(self):
        self.assertEqual(Session(self.root).state()["total"], 0)
        previous = Path.cwd()
        self.addCleanup(os.chdir, previous)
        os.chdir(self.root.parent)
        self.assertEqual(Session(self.root.name).root, self.root)
        with self.assertRaises(ValueError):
            Session(self.root).act("skip")

    def test_select_skip_and_multiple_undos(self):
        original = self.image("1 © 文 #&'💚.jpg")
        data = original.read_bytes()
        other = self.image("2.jpg")
        s = Session(self.root)
        s.act("select")
        copy = self.dest / original.name
        self.assertEqual(copy.read_bytes(), data)
        self.assertEqual(copy.stat().st_mtime_ns, original.stat().st_mtime_ns)
        self.assertEqual(s.current, other)
        s.act("skip")
        self.assertIsNone(s.current)
        self.assertEqual(s.state()["skipped"], 1)
        self.assertEqual(s.selected, 1)
        s.act("undo")
        self.assertEqual(s.current, other)
        self.assertTrue(copy.exists())
        s.act("undo")
        self.assertEqual(s.current, original)
        self.assertFalse(copy.exists())
        self.assertEqual(original.read_bytes(), data)
        self.assertEqual(s.state()["reviewed"], 0)
        self.assertEqual(s.selected, 0)
        s.act("select")
        self.assertEqual(list(self.dest.iterdir()), [copy])

    def test_existing_and_duplicate(self):
        original = self.image()
        self.dest.mkdir()
        copy = self.dest / original.name
        copy.write_bytes(b"other")
        s = Session(self.root)
        with self.assertRaises(OSError):
            s.act("select")
        self.assertEqual(s.revision, 0)
        self.assertEqual(copy.read_bytes(), b"other")
        copy.write_bytes(original.read_bytes())
        before = copy.stat().st_ino
        s.act("select")
        s.act("undo")
        self.assertEqual(copy.stat().st_ino, before)
        self.assertEqual(list(self.dest.iterdir()), [copy])

    def test_changed_copy_blocks_undo(self):
        original = self.image()
        s = Session(self.root)
        s.act("select")
        copy = self.dest / original.name
        copy.write_bytes(b"new data")
        with self.assertRaises(OSError):
            s.act("undo")
        self.assertEqual(s.selected, 1)
        self.assertEqual(s.revision, 1)
        self.assertEqual(copy.read_bytes(), b"new data")

    def test_missing_source(self):
        source = self.image()
        s = Session(self.root)
        source.unlink()
        with self.assertRaises(OSError):
            s.act("select")
        self.assertEqual(s.current, source)
        s.act("skip")
        self.assertIsNone(s.current)

    @patch("photoselect.session.WINDOWS", True)
    def test_windows_handle_and_path_metadata_differ(self):
        source = self.image()
        s = Session(self.root)
        fstat = os.fstat

        def handle_stat(fd):
            fields = list(fstat(fd))
            fields[1] = 0  # Handle file ID differs from the path's file ID.
            return os.stat_result(fields)

        with patch("photoselect.session.os.fstat", handle_stat):
            s.act("select")
            copy = self.dest / source.name
            self.assertEqual(copy.read_bytes(), source.read_bytes())
            s.act("undo")
            self.assertFalse(copy.exists())
            self.assertEqual(s.current, source)

    def test_source_modified_while_copying(self):
        source = self.image()
        s = Session(self.root)

        def modify(original, output, size):
            output.write(original.read())
            with source.open("ab") as writer:
                writer.write(b"changed")

        with patch("photoselect.session.shutil.copyfileobj", modify):
            with self.assertRaisesRegex(OSError, "Source changed"):
                s.act("select")
        self.assertEqual(s.revision, 0)
        self.assertFalse((self.dest / source.name).exists())

    def test_failed_copy_does_not_advance_or_leave_partial_file(self):
        source = self.image()
        s = Session(self.root)

        def fail(original, output, size):
            output.write(original.read(20))
            raise OSError("Disk full")

        with patch("photoselect.session.shutil.copyfileobj", fail):
            with self.assertRaisesRegex(OSError, "Disk full"):
                s.act("select")
        self.assertEqual(s.current, source)
        self.assertEqual(s.selected, 0)
        self.assertFalse((self.dest / source.name).exists())
        s.act("select")
        with patch.object(Path, "unlink", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                s.act("undo")
        self.assertEqual(s.selected, 1)
        self.assertEqual(s.revision, 1)

    def test_video_ranges_selection_and_undo(self):
        original = self.root / "2.MP4"
        original.write_bytes(b"0123456789")
        self.image("10.jpg")
        c = self.client()
        with c.get("/preview/0", headers={"Range": "bytes=2-5"}) as response:
            self.assertEqual(response.status_code, 206)
            self.assertEqual(response.mimetype, "video/mp4")
            self.assertEqual(response.data, b"2345")
        result = c.post("/action", json=dict(action="select", name="2.MP4", revision=0)).json
        self.assertEqual(result["name"], "10.jpg")
        self.assertFalse(result["video"])
        self.assertEqual((self.dest / original.name).read_bytes(), original.read_bytes())
        self.assertEqual(c.get("/preview/0").status_code, 409)
        result = c.post("/action", json=dict(action="undo", name="10.jpg", revision=1)).json
        self.assertTrue(result["video"])
        self.assertFalse((self.dest / original.name).exists())
        self.assertTrue(original.exists())

    def test_video_conversion(self):
        source = self.root / "clip.avi"
        subprocess.run([get_ffmpeg_exe(), "-loglevel", "error", "-f", "lavfi",
                        "-i", "color=size=64x48:duration=0.2", "-c:v", "ffv1", str(source)],
                       check=True)
        with self.client().get("/preview/0?convert=1") as response:
            self.assertEqual(response.mimetype, "video/webm")
            self.assertTrue(response.data.startswith(b"\x1a\x45\xdf\xa3"))

    def test_direct_and_converted_previews(self):
        jpeg = self.image("1.jpg")
        (self.root / "2.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
        self.image("3.tiff")
        c = self.client()
        with c.get("/preview/0") as response:
            self.assertEqual(response.data, jpeg.read_bytes())
        c.post("/action", json=dict(action="skip", revision=0, name="1.jpg"))
        self.assertEqual(c.get("/preview/0").status_code, 409)
        with c.get("/preview/1") as response:
            self.assertEqual(response.mimetype, "image/svg+xml")
            self.assertIn("sandbox", response.headers["Content-Security-Policy"])
        c.post("/action", json=dict(action="skip", revision=1, name="2.svg"))
        with c.get("/preview/2") as response:
            self.assertEqual(response.mimetype, "image/jpeg")
            with Image.open(io.BytesIO(response.data)) as preview:
                preview.verify()

    def test_symlinks(self):
        with tempfile.TemporaryDirectory() as outside:
            source = self.image()
            link = self.root / "link.jpg"
            try:
                link.symlink_to(source)
                self.dest.symlink_to(outside, target_is_directory=True)
            except OSError:
                self.skipTest("Symlinks unavailable")
            s = Session(self.root)
            self.assertEqual(s.names, ["1.jpg"])
            with self.assertRaises(OSError):
                s.act("select")
            self.assertEqual(list(Path(outside).iterdir()), [])
            client = self.client()
            source.unlink()
            source.symlink_to(Path(outside) / "external.jpg")
            self.assertEqual(client.get("/preview/0").status_code, 422)

    def test_traversal_and_request_protection(self):
        self.image()
        c = self.client()
        for path in ("/preview/../1.jpg", "/preview/%2e%2e%2fsecret", "/static/../server.py"):
            self.assertEqual(c.get(path).status_code, 404)
        data = dict(action="select", name="../1.jpg", revision=0)
        self.assertEqual(c.post("/action", json=data).status_code, 409)
        data["name"] = "1.jpg"
        for headers in [{"Origin": "https://other.example"}, {"X-PhotoSelect": "wrong"}]:
            self.assertEqual(c.post("/action", json=data, headers=headers).status_code, 403)
        self.assertEqual(c.get("/", headers={"Host": "other.example"}).status_code, 400)
        self.assertFalse(self.dest.exists())

    def test_concurrent_and_stale_requests(self):
        self.image()
        self.image("2.jpg")
        c = self.client()
        data = dict(action="select", name="1.jpg", revision=0)

        def act(_):
            client = c.application.test_client()
            client.environ_base.update(c.environ_base)
            return client.post("/action", json=data).status_code

        with ThreadPoolExecutor(4) as pool:
            self.assertEqual(sorted(pool.map(act, range(4))), [200, 409, 409, 409])
        undo = dict(action="undo", name="2.jpg", revision=1)
        self.assertEqual(c.post("/action", json=undo).json["selected"], 0)
        self.assertEqual(act(None), 409)
        self.assertEqual(c.post("/action", json=undo).status_code, 409)

    def test_bad_files(self):
        (self.root / "bad.jpg").write_bytes(b"broken")
        (self.root / "unknown.raw").write_bytes(b"unsupported")
        c = self.client()
        for i, name in enumerate(("bad.jpg", "unknown.raw")):
            self.assertEqual(c.get(f"/preview/{i}").status_code, 422)
            result = c.post("/action", json=dict(action="skip", revision=i, name=name))
            self.assertEqual(result.json["skipped"], i + 1)

    def test_resized_orientation_and_original_copy(self):
        exif = Image.Exif()
        exif[274] = 6
        source = self.root / "wide.jpg"
        Image.new("RGB", (4000, 2000)).save(source, exif=exif)
        c = self.client()
        with c.get("/preview/0") as response:
            self.assertEqual(response.headers["X-Resolution"], "2000x4000")
            with Image.open(io.BytesIO(response.data)) as im:
                self.assertEqual(im.size, (1536, 3072))
        c.post("/action", json=dict(action="select", revision=0, name=source.name))
        self.assertEqual((self.dest / source.name).read_bytes(), source.read_bytes())

    def test_large_index(self):
        for i in range(10000):
            (self.root / f"{i}.jpg").touch()
        s = Session(self.root)
        self.assertEqual(s.names[-1], "9999.jpg")
        for _ in range(10000):
            s.act("skip")
        self.assertEqual(s.state()["skipped"], 10000)
