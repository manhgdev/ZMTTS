# -*- coding: utf-8 -*-
"""
Tải toàn bộ danh sách giọng + audio preview từ voice.saydi.ai/api/samples
và tích hợp (merge) vào thư viện ZMTTS (audio/*.mp3 + data/voices.json).

Chạy:  python3 tools/import_saydi_voices.py
Yêu cầu: ffmpeg và ffprobe trong PATH (chỉ dùng cho mẫu chưa có preview_url MP3 và đo duration).
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import re
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

if __package__:
    from .voice_catalog import LANG_MAP, read_catalog, write_catalog
else:
    from voice_catalog import LANG_MAP, read_catalog, write_catalog

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent.parent
AUDIO_OUT = HERE / "audio"
DATA_OUT = HERE / "data" / "voices.json"
RAW_OUT = HERE / ".cache" / "saydi_voices.json"

SAYDI_BASE = "https://voice.saydi.ai"
SAMPLES_URL = f"{SAYDI_BASE}/api/samples"
MP3_BITRATE = "64k"
SCRIPT_PREVIEW_CHARS = 400
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)



def strip_accents(text: str) -> str:
    text = text.replace("Đ", "D").replace("đ", "d")
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def slugify(text: str) -> str:
    ascii_text = strip_accents(text).lower()
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", ascii_text)).strip("-")


def format_script(text: str | None) -> str:
    if not text:
        return ""
    collapsed = re.sub(r"\s+", " ", text.strip())
    if len(collapsed) <= SCRIPT_PREVIEW_CHARS:
        return collapsed
    return collapsed[:SCRIPT_PREVIEW_CHARS].rsplit(" ", 1)[0] + "…"


def http_get_bytes(url: str, timeout: int = 30, retries: int = 3) -> bytes:
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "*/*",
                "Referer": f"{SAYDI_BASE}/",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(0.6 * attempt)
    raise RuntimeError(f"GET failed after {retries} tries ({url}): {last_err}")


def probe_duration(path: Path) -> float:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return round(float(result.stdout.strip()), 1)


def encode_mp3(src_path: Path, dst_path: Path) -> None:
    tmp_mp3 = dst_path.with_suffix(".mp3.part")
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(src_path),
            "-ac",
            "1",
            "-b:a",
            MP3_BITRATE,
            "-f",
            "mp3",
            str(tmp_mp3),
        ],
        check=True,
    )
    tmp_mp3.replace(dst_path)


def fetch_samples(use_cache: bool) -> list[dict]:
    if use_cache and RAW_OUT.exists():
        return json.loads(RAW_OUT.read_text(encoding="utf-8"))
    raw_bytes = http_get_bytes(SAMPLES_URL, timeout=60)
    samples = json.loads(raw_bytes.decode("utf-8"))
    if not samples:
        raise ValueError("Saydi trả về danh sách trống")
    for sample in samples:
        sample.pop("languages", None)
    RAW_OUT.parent.mkdir(parents=True, exist_ok=True)
    RAW_OUT.write_text(
        json.dumps(samples, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return samples


def language_code(sample: dict) -> str:
    code = (sample.get("language") or "").strip().lower()
    if code not in LANG_MAP:
        raise ValueError(f"Mã ngôn ngữ chưa có trong data/languages.json: {code!r}")
    return code


def voice_metadata(sample: dict) -> dict:
    return {
        "gender": sample.get("gender") or None,
        "age": sample.get("age") or None,
        "accent": sample.get("accent") or None,
        "locale": sample.get("locale") or None,
        "category": sample.get("category") or None,
        "useCase": sample.get("use_case") or None,
        "description": sample.get("description") or None,
    }


def process_one(sample: dict, slug: str, force: bool) -> tuple[dict | None, str | None]:
    mp3_path = AUDIO_OUT / f"{slug}.mp3"
    code = language_code(sample)
    display_name = (
        (sample.get("display_name") or "").strip()
        or (sample.get("voice_id") or "").strip()
        or (sample.get("name") or "").strip()
    )
    script = format_script(sample.get("transcript_preview") or sample.get("demo_text"))

    try:
        if force or not mp3_path.exists() or mp3_path.stat().st_size == 0:
            preview_url = (sample.get("preview_url") or "").strip()
            if preview_url:
                data = http_get_bytes(preview_url, timeout=45)
                tmp_path = mp3_path.with_suffix(".mp3.part")
                tmp_path.write_bytes(data)
                tmp_path.replace(mp3_path)
            else:
                sample_name = urllib.parse.quote(sample["name"], safe="")
                fallback_url = f"{SAYDI_BASE}/api/samples/{sample_name}/audio"
                data = http_get_bytes(fallback_url, timeout=60)
                ext = Path(sample.get("audio_file") or "clip.wav").suffix or ".wav"
                with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tf:
                    tf.write(data)
                    tmp_src = Path(tf.name)
                try:
                    encode_mp3(tmp_src, mp3_path)
                finally:
                    tmp_src.unlink(missing_ok=True)

        duration = probe_duration(mp3_path)
        size_kb = max(1, round(mp3_path.stat().st_size / 1024))
        entry = {
            "id": slug,
            "name": display_name,
            "language": code,
            **voice_metadata(sample),
            "audio": f"audio/{slug}.mp3",
            "duration": duration,
            "sizeKb": size_kb,
            "script": script,
            "source": "saydi",
            "saydiId": sample.get("voice_id") or sample.get("name"),
        }
        return entry, None
    except Exception as exc:
        return None, f"{sample.get('voice_id') or sample.get('name')}: {exc}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Import SaydiVoice catalog into ZMTTS.")
    parser.add_argument("--workers", type=int, default=16, help="Số luồng tải song song (mặc định: 16)")
    parser.add_argument("--force", action="store_true", help="Tải lại toàn bộ audio kể cả file đã tồn tại")
    parser.add_argument("--use-cache", action="store_true", help="Dùng lại .cache/saydi_voices.json thay vì gọi API")
    args = parser.parse_args()

    AUDIO_OUT.mkdir(parents=True, exist_ok=True)
    DATA_OUT.parent.mkdir(parents=True, exist_ok=True)

    print(f"Đang lấy danh sách giọng từ {SAMPLES_URL} ...")
    samples = fetch_samples(use_cache=args.use_cache)
    print(f"Tìm thấy {len(samples)} giọng từ SaydiVoice -> đã lưu raw JSON tại {RAW_OUT}")

    # Gán slug duy nhất, không trùng với giọng cũ trong ZMTTS
    tasks: list[tuple[dict, str]] = []
    used_slugs: set[str] = set()
    for sample in samples:
        lang_label = LANG_MAP[language_code(sample)]
        raw_key = sample.get("voice_id") or sample.get("name") or "voice"
        base_slug = f"{slugify(lang_label)}--saydi-{slugify(raw_key)}"
        slug = base_slug
        idx = 2
        while slug in used_slugs:
            slug = f"{base_slug}-{idx}"
            idx += 1
        used_slugs.add(slug)
        tasks.append((sample, slug))

    imported: list[dict] = []
    errors: list[str] = []
    total = len(tasks)
    done = 0

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(process_one, sample, slug, args.force): slug
            for sample, slug in tasks
        }
        for fut in concurrent.futures.as_completed(futures):
            entry, err = fut.result()
            done += 1
            if entry:
                imported.append(entry)
            if err:
                errors.append(err)
            if done % 100 == 0 or done == total:
                print(f"  Tiến độ: {done}/{total} (thành công: {len(imported)}, lỗi: {len(errors)})")

    if not imported:
        raise ValueError("Không có giọng Saydi để cập nhật")
    if errors:
        print(f"Có {len(errors)} giọng lỗi:")
        for e in errors[:20]:
            print(f"  - {e}")
        return 1

    imported.sort(key=lambda v: (LANG_MAP[v["language"]], v["name"].lower(), v["id"]))

    # Giữ nguyên các giọng ZMTTS gốc (không phải saydi) và merge giọng Saydi vào
    existing_voices: list[dict] = []
    if DATA_OUT.exists():
        existing_voices = [
            v for v in read_catalog(DATA_OUT)
            if v.get("source") != "saydi" and "--saydi-" not in v.get("id", "")
        ]

    merged = existing_voices + imported
    write_catalog(DATA_OUT, merged)

    saydi_mb = sum(v["sizeKb"] for v in imported) / 1024
    total_mb = sum(v["sizeKb"] for v in merged) / 1024
    print(
        f"\nHoàn tất: {len(existing_voices)} giọng gốc + {len(imported)} giọng Saydi = "
        f"{len(merged)} giọng ({saydi_mb:.1f} MB mới, tổng {total_mb:.1f} MB) -> {DATA_OUT}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
