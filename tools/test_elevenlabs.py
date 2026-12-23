import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from . import import_elevenlabs as importer


class ElevenLabsTest(unittest.TestCase):
    def test_catalog(self):
        directory = importer.OUTPUT
        labels = json.loads((directory / "languages.json").read_bytes())
        summary = json.loads((directory / "voices.json").read_bytes())
        counts = {item["code"]: item["count"] for item in labels}
        self.assertEqual(len(counts), 55)
        self.assertEqual(counts["vi"], 1031)
        self.assertEqual({f.stem for f in (directory / "voices").glob("*.json")}, set(counts))
        pairs, ids = set(), set()
        previews = 0
        for code, count in counts.items():
            rows = json.loads((directory / "voices" / f"{code}.json").read_bytes())["voices"]
            self.assertEqual(len(rows), count)
            for row in rows:
                self.assertEqual(set(row), {"id", "name", "source", "providerId", "language", *importer.OPTIONAL})
                self.assertEqual(row["source"], "elevenlabs")
                self.assertEqual(row["language"], code)
                self.assertEqual(row["id"], "elevenlabs--" + row["providerId"])
                self.assertNotIn((code, row["providerId"]), pairs)
                pairs.add((code, row["providerId"]))
                ids.add(row["providerId"])
                if row["audio"]:
                    self.assertTrue(row["audio"].startswith("https://"))
                    previews += 1
        self.assertEqual((len(ids), len(pairs)), (8158, 13802))
        self.assertEqual(summary, dict(source="elevenlabs", uniqueCount=len(ids),
                                       recordCount=len(pairs), languageCount=len(counts),
                                       previewCount=previews))

    def test_repeat_import_preserves_names_and_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "out"
            uid = "A" * 20
            for lang in ("vi", "en"):
                (root / f"{lang}.json").write_text(json.dumps([dict(id=uid, name=lang)] * 2))
            groups = importer.read_cache(root, out)
            self.assertEqual(groups["vi"][uid]["name"], "vi")
            self.assertEqual(groups["en"][uid]["name"], "en")
            self.assertIsNone(groups["vi"][uid]["audio"])
            groups["vi"][uid]["gender"] = "female"
            importer.write(groups, out)
            snapshot = {p: p.read_bytes() for p in out.rglob("*.json")}
            self.assertEqual(importer.write(importer.read_cache(root, out), out)["recordCount"], 2)
            self.assertEqual(snapshot, {p: p.read_bytes() for p in out.rglob("*.json")})

    def test_incomplete_cache_is_rejected_before_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "out"
            (out / "voices").mkdir(parents=True)
            (out / "voices/en.json").write_text('{"voices":[]}')
            (root / "vi.json").write_text(json.dumps([dict(id="A" * 20, name="Test")]))
            with self.assertRaisesRegex(ValueError, "thiếu ngôn ngữ: en"):
                importer.read_cache(root, out)
            self.assertFalse((out / "voices/vi.json").exists())

    def test_sync_uses_matching_language_and_paginates(self):
        rows = {"a": {}, "b": {}}
        responses = [
            dict(has_more=True, voices=[dict(voice_id="a", language="en", gender="male",
                 preview_url="https://example.org/en.mp3", verified_languages=[
                     dict(language="vi", preview_url="https://example.org/vi.mp3")])]),
            dict(has_more=False, voices=[dict(voice_id="b", language="vi",
                 preview_url="javascript:bad", accent="northern")]),
        ]
        with patch.object(importer, "urlopen", side_effect=[
            io.BytesIO(json.dumps(data).encode()) for data in responses
        ]) as api:
            importer.refresh("vi", rows, "test")
        self.assertEqual(api.call_count, 2)
        self.assertIn("page=1", api.call_args.args[0].full_url)
        self.assertEqual(rows["a"]["audio"], "https://example.org/vi.mp3")
        self.assertEqual(rows["a"]["gender"], "male")
        self.assertIsNone(rows["b"]["audio"])
        self.assertEqual(rows["b"]["accent"], "northern")
