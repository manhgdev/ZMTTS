import hashlib
import unittest

from .prepare_elevenlabs import LANGS, ROOT
from .publish_native import reject
from .voice_catalog import CATALOG_PATH, read_catalog


class NativeCatalogTest(unittest.TestCase):
    def test_offline_rows_are_unique_and_match_audio(self):
        seen = set()
        for row in read_catalog(CATALOG_PATH):
            if row["source"] != "elevenlabs":
                continue
            key = row["language"], row["providerId"]
            self.assertIn(key[0], LANGS)
            self.assertNotIn(key, seen)
            seen.add(key)
            self.assertEqual(row["audio"], f"audio/{row['id']}.mp3")
            audio = ROOT / row["audio"]
            self.assertEqual(
                hashlib.sha256(audio.read_bytes()).hexdigest(), row["sha256"]
            )
            self.assertTrue(row["script"].strip())
            self.assertFalse(row["script"].endswith(("…", "...")))
        self.assertTrue(seen)

    def test_skip_unusable_references(self):
        row = {"audio": "https://example.org/sample.mp3", "language": "en"}
        meta = {
            "url": row["audio"],
            "duration": 7,
            "script": "A real sentence.",
            "compression": 1,
            "no_speech": 0.1,
            "logprob": -0.05,
        }
        self.assertIsNone(reject(meta, row))
        for changes in (
            {"script": ""},
            {"script": "Partial…"},
            {"duration": 21},
            {"no_speech": 0.9},
            {"compression": 5},
            {"logprob": -2},
            {"languageConfidence": 0.99, "detected": "de"},
            {"url": "different"},
        ):
            self.assertIsNotNone(reject({**meta, **changes}, row))
