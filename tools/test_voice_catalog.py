"""Chạy từ thư mục dự án bằng python3 -m unittest tools.test_voice_catalog."""
import json
import tempfile
import unittest
from pathlib import Path

from .voice_catalog import (
    CANONICAL_USE_CASES,
    CATALOG_PATH,
    FIELDS,
    SUMMARY_FIELDS,
    normalize_voice_name,
    read_catalog,
    write_catalog,
)


class CatalogTest(unittest.TestCase):
    def test_single_display_name_is_independent_of_speech_language(self):
        rows = [
            dict(id="sample-vn", name="  Thắm  -  Giọng Nữ  ", language="en",
                 audio="audio/sample-vn.mp3", script="  Nội dung  gốc! ", source="zmtts"),
            dict(id="sample-en", name="James – Bright & Natural  [vi]", language="vi",
                 audio="audio/sample-en.mp3", source="saydi"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            catalog = Path(directory) / "voices.json"
            write_catalog(catalog, rows)
            full = read_catalog(catalog)
            self.assertEqual([v["name"] for v in full], ["Thắm - Giọng Nữ", "James – Bright & Natural [vi]"])
            self.assertEqual([v["gender"] for v in full], ["female", "male"])
            for v in full:
                self.assertIn(v["useCase"], CANONICAL_USE_CASES)
                self.assertTrue(v["tone"])
                self.assertTrue(v["description"])
            for before, after in zip(rows, full, strict=True):
                for key in ("id", "language", "audio", "script"):
                    self.assertEqual(before.get(key), after[key])
            for invalid in ("  ", None, {"vi": "Tên"}):
                with self.assertRaises(ValueError):
                    normalize_voice_name(invalid)

    def test_shared_index_and_details(self):
        index = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        rows = read_catalog(CATALOG_PATH)
        self.assertEqual(len(rows), len({row["id"] for row in rows}))
        for summary, row in zip(index["voices"], rows, strict=True):
            self.assertEqual(row["name"], normalize_voice_name(row["name"]))
            self.assertIn(row["gender"], ("male", "female"))
            self.assertIn(row["useCase"], CANONICAL_USE_CASES)
            self.assertTrue(isinstance(row["tone"], str) and row["tone"].strip())
            self.assertTrue(isinstance(row["description"], str) and row["description"].strip())
            expected = set(FIELDS)
            if row["source"] == "elevenlabs":
                expected.update(("providerId", "sha256", "scriptSource"))
                self.assertEqual(row["id"], f"elevenlabs--{row['language']}--{row['providerId']}")
                self.assertTrue(row["script"])
                self.assertTrue(1 <= row["duration"] <= 20)
            self.assertEqual(set(row), expected)
            self.assertTrue((CATALOG_PATH.parents[1] / row["audio"]).is_file())
            self.assertTrue(set(SUMMARY_FIELDS).issubset(summary.keys()))
            self.assertEqual(summary.get("hasScript", True), bool(row["script"]))
            for key in summary.keys() - {"hasScript"}:
                self.assertEqual(summary[key], row[key])
        with tempfile.TemporaryDirectory() as directory:
            copy = Path(directory) / "voices.json"
            write_catalog(copy, rows)
            self.assertEqual(read_catalog(copy), rows)
            for file in copy.parent.rglob("*.json"):
                original = CATALOG_PATH.parent / file.relative_to(copy.parent)
                self.assertEqual(json.loads(file.read_bytes()), json.loads(original.read_bytes()))
