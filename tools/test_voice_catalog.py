"""Chạy từ thư mục dự án bằng python3 -m unittest tools.test_voice_catalog."""
import json
import tempfile
import unittest
from pathlib import Path

from .voice_catalog import CATALOG_PATH, FIELDS, read_catalog, write_catalog


class CatalogTest(unittest.TestCase):
    def test_shared_index_and_details(self):
        index = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        rows = read_catalog(CATALOG_PATH)
        self.assertEqual(len(rows), len({row["id"] for row in rows}))
        for summary, row in zip(index["voices"], rows, strict=True):
            expected = set(FIELDS)
            if row["source"] == "elevenlabs":
                expected.update(("providerId", "sha256", "scriptSource"))
                self.assertEqual(row["id"], f"elevenlabs--{row['language']}--{row['providerId']}")
                self.assertTrue(row["script"])
                self.assertTrue(1 <= row["duration"] <= 20)
            self.assertEqual(set(row), expected)
            self.assertTrue((CATALOG_PATH.parents[1] / row["audio"]).is_file())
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
