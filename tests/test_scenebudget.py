import json
import shutil
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from scenebudget import scan, main, model_stats

def png(width, height):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes((width+1)*height))) + chunk(b"IEND", b""))

class Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
    def tearDown(self):
        self.temp.cleanup()
    def test_triangle_modes(self):
        doc = {"accessors": [{"count": 9}, {"count": 6}], "meshes": [{"primitives": [
            {"indices": 0}, {"attributes": {"POSITION": 1}, "mode": 5},
            {"indices": 0, "mode": 1}]}]}
        self.assertEqual(model_stats(doc)["triangles"], 7)
    def test_glb(self):
        doc = {"asset": {"version": "2.0"}, "accessors": [{"count": 12}], "meshes": [{"primitives": [{"indices": 0}]}]}
        data = json.dumps(doc).encode()
        data += b" " * (-len(data) % 4)
        (self.root/"test.glb").write_bytes(struct.pack("<4sII", b"glTF", 2, 20+len(data)) + struct.pack("<I4s", len(data), b"JSON") + data)
        self.assertEqual(scan(self.root)["assets"][0]["triangles"], 4)
    def test_textures_duplicates_budgets(self):
        a = self.root/"a.png"
        a.write_bytes(png(16, 8))
        shutil.copy(a, self.root/"b.png")
        result = scan(self.root, {"max_texture_dimension": 8})
        self.assertEqual(result["summary"]["findings"], 2)
        self.assertEqual(result["duplicates"], [["a.png","b.png"]])
        self.assertEqual(result["assets"][0]["rgba8_bytes"], 512)
    def test_jpeg_dimensions(self):
        (self.root/"test.jpg").write_bytes(bytes.fromhex("ffd8ffc0000b08000800100301011100ffd9"))
        self.assertEqual(scan(self.root)["assets"][0]["width"], 16)
    def test_invalid_asset_ci(self):
        (self.root/"bad.glb").write_bytes(b"bad")
        self.assertEqual(main([str(self.root), "--strict"]), 1)
    def test_report_and_empty(self):
        dest = self.root/"report.json"
        self.assertEqual(main([str(self.root), "--output", str(dest), "--strict"]), 0)
        self.assertEqual(json.loads(dest.read_text())["summary"]["assets"], 0)

if __name__ == "__main__":
    unittest.main()
