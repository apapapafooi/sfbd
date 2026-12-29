import hashlib
import json
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
GENERATOR = REPO_ROOT / "make_econgrowth.py"


class GeneratorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.temp.name)
        cls.outputs = []
        for name in ("first", "second"):
            output = cls.base / name
            subprocess.run(
                [sys.executable, str(GENERATOR), "--no-build", str(output)],
                cwd=REPO_ROOT,
                check=True,
                capture_output=True,
                text=True,
            )
            cls.outputs.append(output)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_required_project_files_exist(self):
        root = self.outputs[0]
        required = (
            "build.gradle",
            "gradle.properties",
            "src/main/java/com/econgrowth/EconMod.java",
            "src/main/resources/fabric.mod.json",
            "src/main/resources/assets/econgrowth/textures/gui/panel.png",
            "src/main/java/com/econgrowth/common/economy/Money.java",
            "src/main/java/com/econgrowth/common/market/MarketPriceEngine.java",
            "src/test/java/com/econgrowth/common/market/MarketPriceEngineTest.java",
        )
        for relative in required:
            with self.subTest(path=relative):
                self.assertTrue((root / relative).is_file(), relative)

    def test_all_generated_json_is_valid(self):
        files = list(self.outputs[0].rglob("*.json"))
        self.assertGreater(len(files), 10)
        for path in files:
            with self.subTest(path=path.relative_to(self.outputs[0])):
                json.loads(path.read_text(encoding="utf-8"))

    def test_generated_png_chunks_and_checksums(self):
        files = list(self.outputs[0].rglob("*.png"))
        self.assertGreaterEqual(len(files), 8)
        for path in files:
            with self.subTest(path=path.relative_to(self.outputs[0])):
                data = path.read_bytes()
                self.assertEqual(data[:8], bytes.fromhex("89504e470d0a1a0a"))
                offset = 8
                saw_header = False
                saw_end = False
                while offset < len(data):
                    length = struct.unpack(">I", data[offset:offset + 4])[0]
                    chunk_type = data[offset + 4:offset + 8]
                    chunk_data = data[offset + 8:offset + 8 + length]
                    expected_crc = struct.unpack(">I", data[offset + 8 + length:offset + 12 + length])[0]
                    self.assertEqual(zlib.crc32(chunk_type + chunk_data) & 0xffffffff, expected_crc)
                    if chunk_type == b"IHDR":
                        self.assertEqual(len(chunk_data), 13)
                        width, height = struct.unpack(">II", chunk_data[:8])
                        self.assertGreater(width, 0)
                        self.assertGreater(height, 0)
                        saw_header = True
                    if chunk_type == b"IEND":
                        saw_end = True
                        break
                    offset += 12 + length
                self.assertTrue(saw_header)
                self.assertTrue(saw_end)

    def test_generated_textures_are_reproducible(self):
        first, second = self.outputs
        first_files = sorted(p.relative_to(first) for p in first.rglob("*.png"))
        second_files = sorted(p.relative_to(second) for p in second.rglob("*.png"))
        self.assertEqual(first_files, second_files)
        for relative in first_files:
            a = hashlib.sha256((first / relative).read_bytes()).digest()
            b = hashlib.sha256((second / relative).read_bytes()).digest()
            self.assertEqual(a, b, str(relative))

    def test_core_economy_and_multiplayer_features_are_generated(self):
        source = (self.outputs[0] / "src/main/java/com/econgrowth/EconMod.java").read_text(encoding="utf-8")
        required_features = (
            "record ActionPayload",
            "record SnapshotPayload",
            "record OpenGuiPayload",
            "class NpcOrder",
            "refreshNpcOrders",
            "updateCaravan",
            "gainWorld",
            "traderRep",
            "selectedTrader",
            "caravanUntil",
            "drawPanel",
        )
        for feature in required_features:
            with self.subTest(feature=feature):
                self.assertIn(feature, source)

    def test_domain_logic_is_separated_from_minecraft_gui(self):
        root = self.outputs[0]
        market = (root / "src/main/java/com/econgrowth/common/market/MarketPriceEngine.java").read_text(encoding="utf-8")
        money = (root / "src/main/java/com/econgrowth/common/economy/Money.java").read_text(encoding="utf-8")
        self.assertNotIn("net.minecraft", market)
        self.assertIn("Math.exp", market)
        self.assertIn("Math.addExact", money)
        self.assertIn("Math.max(minPrice, Math.min(maxPrice, result))", market)

    def test_mod_metadata_targets_supported_runtime(self):
        metadata = json.loads(
            (self.outputs[0] / "src/main/resources/fabric.mod.json").read_text(encoding="utf-8")
        )
        self.assertEqual(metadata["id"], "econgrowth")
        self.assertEqual(metadata["depends"]["minecraft"], "~1.21.1")
        self.assertEqual(metadata["depends"]["java"], ">=21")


if __name__ == "__main__":
    unittest.main()
