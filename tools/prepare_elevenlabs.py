"""Prepare licensed ZMTTS references locally. No TTS API calls or publication."""

import argparse
import concurrent.futures
import hashlib
import json
import re
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
LANGS = ["vi", "en", "de", "fr", "es", "pt", "it", "ja", "ko", "zh"]
CACHE = ROOT / ".cache" / "native"
HOSTS = {"api.us.elevenlabs.io", "storage.googleapis.com", "api.elevenlabs.io"}


def entries(langs):
    for code in langs:
        path = ROOT / "data/elevenlabs/voices" / (code + ".json")
        for row in json.loads(path.read_bytes())["voices"]:
            uid = row["providerId"]
            if row["language"] != code or not re.fullmatch("[A-Za-z0-9]{20}", uid):
                raise ValueError(f"Invalid row in {path}")
            yield f"elevenlabs--{code}--{uid}", row


def save(path, row):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(row, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def prepare(item, client):
    import httpx

    uid, row = item
    url = row["audio"]
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in HOSTS:
        raise ValueError(uid)
    path = CACHE / (uid + ".mp3")
    meta = path.with_suffix(".json")
    if (
        path.is_file()
        and meta.is_file()
        and json.loads(meta.read_bytes())["url"] == url
    ):
        return
    for attempt in range(5):
        try:
            with tempfile.TemporaryDirectory(dir=CACHE) as directory:
                raw = Path(directory) / "sample"
                dst = raw.with_suffix(".mp3")
                with client.stream("GET", url) as response:
                    if response.status_code == 429:
                        time.sleep(
                            max(30, int(response.headers.get("retry-after", 30)))
                        )
                        continue
                    response.raise_for_status()
                    with raw.open("wb") as f:
                        for block in response.iter_bytes():
                            f.write(block)
                            if f.tell() > 16 * 1024 * 1024:
                                raise ValueError("Sample too large")
                subprocess.run(
                    [
                        "ffmpeg",
                        "-nostdin",
                        "-loglevel",
                        "error",
                        "-i",
                        str(raw),
                        "-vn",
                        "-map_metadata",
                        "-1",
                        "-t",
                        "19.8",
                        "-ac",
                        "1",
                        "-ar",
                        "24000",
                        "-b:a",
                        "64k",
                        str(dst),
                    ],
                    check=True,
                )
                duration = float(
                    subprocess.check_output(
                        [
                            "ffprobe",
                            "-v",
                            "error",
                            "-show_entries",
                            "format=duration",
                            "-of",
                            "csv=p=0",
                            str(dst),
                        ]
                    )
                )
                if not 1 <= duration <= 20:
                    raise ValueError(f"Invalid duration {duration}")
                digest = hashlib.sha256(dst.read_bytes()).hexdigest()
                dst.replace(path)
                save(
                    meta, {"url": url, "duration": round(duration, 3), "sha256": digest}
                )
                return
        except (
            ValueError,
            OSError,
            httpx.HTTPError,
            subprocess.CalledProcessError,
        ) as error:
            if attempt == 4:
                return uid, type(error).__name__
            time.sleep(2**attempt)
    return uid, "rate limited"


def download(langs):
    import httpx

    CACHE.mkdir(parents=True, exist_ok=True)
    with (
        httpx.Client(timeout=35, follow_redirects=True, trust_env=False) as client,
        concurrent.futures.ThreadPoolExecutor(5) as pool,
    ):
        for i, error in enumerate(
            pool.map(lambda item: prepare(item, client), entries(langs)), 1
        ):
            if error:
                print(error, flush=True)
            if i % 100 == 0:
                print(i, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--languages", nargs="+", choices=LANGS, default=LANGS)
    args = parser.parse_args()
    download(args.languages)
