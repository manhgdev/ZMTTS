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
        self.assertTrue(0 < len(counts) <= 55)
        self.assertTrue(0 < counts["vi"] <= 1031)
        self.assertEqual({f.stem for f in (directory / "voices").glob("*.json")}, set(counts))
        pairs, ids = set(), set()
        previews = 0
        for code, count in counts.items():
            rows = json.loads((directory / "voices" / f"{code}.json").read_bytes())["voices"]
            self.assertEqual(len(rows), count)
            for row in rows:
                self.assertEqual(row["name"], importer.normalize_voice_name(row["name"]))
            self.assertEqual(len({r["audio"] for r in rows}), count)
            self.assertEqual(len({" ".join(r["name"].casefold().split()) for r in rows}), count)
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
        self.assertEqual(previews, len(pairs))
        self.assertTrue(0 < len(ids) <= 8158)
        self.assertTrue(len(ids) <= len(pairs) <= 13802)
        self.assertEqual(summary, dict(source="elevenlabs", uniqueCount=len(ids),
                                       recordCount=len(pairs), languageCount=len(counts),
                                       previewCount=previews))

    def test_remove_duplicates_in_each_language(self):
        groups = {"vi": {"1": {"name": "Lan  Anh", "audio": "one"},
                         "2": {"name": "lan anh", "audio": "two"},
                         "3": {"name": "Lan", "audio": "one"}},
                  "en": {"1": {"name": "Lan Anh", "audio": "other"}}}
        result = importer.playable_only(groups)
        self.assertEqual(list(result["vi"]), ["1"])
        self.assertEqual(list(result["en"]), ["1"])

    def test_prune_requires_complete_checks_and_keeps_other_languages(self):
        groups = {"vi": {"a": {"audio": "one"}, "b": {"audio": None}},
                  "en": {"a": {"audio": "two"}}}
        results = {importer.hashlib.sha256(b"one").hexdigest(): "ok"}
        with self.assertRaises(ValueError):
            importer.playable_only(groups, results)
        results[importer.hashlib.sha256(b"two").hexdigest()] = "429"
        with self.assertRaises(ValueError):
            importer.playable_only(groups, results)
        results[importer.hashlib.sha256(b"two").hexdigest()] = "404"
        self.assertEqual(importer.playable_only(groups, results), {"vi": {"a": {"audio": "one"}}})

    def test_new_voice_names_are_normalized_before_merge_or_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            output = cache / "out"
            uid = "B" * 20
            for language, names in {
                "vi": ["  Jane – Warm  Voice ", "Jane – Warm Voice"],
                "en": ["Mai   Anh – Giọng  Nữ", "Mai Anh – Giọng Nữ"],
            }.items():
                rows = [dict(id=uid, name=name) for name in names]
                (cache / f"{language}.json").write_text(json.dumps(rows), encoding="utf-8")
            groups = importer.read_cache(cache, output)
            self.assertEqual(groups["en"][uid]["name"], "Mai Anh – Giọng Nữ")
            self.assertEqual(groups["vi"][uid]["name"], "Jane – Warm Voice")
            importer.write(groups, output)
            original = {file: file.read_bytes() for file in output.rglob("*.json")}
            groups["vi"][uid]["name"] = "Changed"
            groups["en"][uid]["name"] = "  "
            with self.assertRaises(ValueError):
                importer.write(groups, output)
            self.assertEqual(original, {file: file.read_bytes() for file in output.rglob("*.json")})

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

    def test_public_previews_require_matching_id_and_language(self):
        groups = {"vi": {"a": {}, "b": {}}, "fr": {"a": {}}}
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "en.json").write_text(json.dumps({"voices": [
                dict(voice_id="a", language="en", preview_url="https://example.org/en.mp3",
                     verified_languages=[dict(language="vi", preview_url="https://example.org/vi.mp3")])
            ]}))
            importer.import_responses(groups, folder)
        self.assertEqual(groups["vi"]["a"]["audio"], "https://example.org/vi.mp3")
        self.assertEqual(groups["vi"]["b"], {})
        self.assertEqual(groups["fr"]["a"], {})

    def test_sync_all_reads_multilingual_voice_once_and_retries(self):
        groups = {"en": {"a": {}}, "vi": {"a": {}}, "fr": {"a": {}}}
        data = dict(has_more=False, voices=[dict(voice_id="a", language="en",
            preview_url="https://example.org/en.mp3", verified_languages=[
                dict(language="vi", preview_url="https://example.org/vi.mp3")])])
        limited = importer.HTTPError("https://example.org", 429, "limited", {"Retry-After":"15"}, None)
        self.addCleanup(limited.close)
        with patch.object(importer.time, "sleep") as sleep, patch.object(
                importer, "urlopen", side_effect=[limited, io.BytesIO(json.dumps(data).encode())]) as api:
            importer.refresh_catalog(groups, "test")
        sleep.assert_called_once_with(15)
        self.assertEqual(api.call_count, 2)
        self.assertNotIn("language=", api.call_args.args[0].full_url)
        self.assertEqual(groups["en"]["a"]["audio"], "https://example.org/en.mp3")
        self.assertEqual(groups["vi"]["a"]["audio"], "https://example.org/vi.mp3")
        self.assertEqual(groups["fr"]["a"], {})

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
