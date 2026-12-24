"""Import a language cache and optionally refresh matching ElevenLabs metadata."""
import argparse
import hashlib
import json
import os
import re
import time
from urllib.error import HTTPError
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

if __package__:
    from .voice_catalog import LANG_MAP, _save, normalize_voice_name
else:
    from voice_catalog import LANG_MAP, _save, normalize_voice_name

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data/elevenlabs"
LABELS = {**LANG_MAP, **{code: "Tiếng " + label for code, label in {
    "af": "Afrikaans", "az": "Azerbaijan", "bg": "Bulgaria", "bn": "Bengal",
    "ca": "Catalan", "et": "Estonia", "fa": "Ba Tư", "he": "Do Thái",
    "hy": "Armenia", "ka": "Gruzia", "kk": "Kazakh", "km": "Khmer",
    "lo": "Lào", "lt": "Litva", "lv": "Latvia", "my": "Myanmar",
    "ne": "Nepal", "no": "Na Uy", "si": "Sinhala", "sk": "Slovakia",
    "sl": "Slovenia", "sr": "Serbia", "sw": "Swahili", "th": "Thái",
    "ur": "Urdu", "uz": "Uzbek",
}.items()}}
OPTIONAL = ("audio", "duration", "script", "gender", "accent", "category", "description")


def read_cache(folder, output):
    groups = {}
    for path in sorted(folder.glob("*.json")):
        code = path.stem.lower()
        if not re.fullmatch("[a-z]{2,3}", code) or code in groups:
            raise ValueError(f"Mã ngôn ngữ không hợp lệ hoặc trùng: {path.name}")
        old = output / "voices" / f"{code}.json"
        previous = {}
        if old.exists():
            previous = {r["providerId"]: r for r in json.loads(old.read_text("utf-8"))["voices"]}
        rows = {}
        for item in json.loads(path.read_text("utf-8-sig")):
            uid, name = item["id"], normalize_voice_name(item.get("name"))
            if not re.fullmatch("[a-zA-Z0-9]{20}", uid):
                raise ValueError(f"ID hoặc tên không hợp lệ trong {path}")
            if uid in rows:
                if rows[uid]["name"] != name:
                    raise ValueError(f"Hai tên cho {uid} trong {path}")
                continue
            rows[uid] = dict(id=f"elevenlabs--{uid}", name=name, language=code,
                             source="elevenlabs", providerId=uid,
                             **{k: previous.get(uid, {}).get(k) for k in OPTIONAL})
        if not rows:
            raise ValueError(f"Danh mục trống: {path}")
        groups[code] = rows
    if not groups:
        raise ValueError(f"Không có JSON trong {folder}")
    existing = {p.stem for p in (output / "voices").glob("*.json")}
    missing = existing.difference(groups)
    if missing:
        raise ValueError("Cache thiếu ngôn ngữ: " + ", ".join(sorted(missing)))
    return groups


def apply_metadata(code, rows, batch):
    for voice in batch:
        row = rows.get(voice["voice_id"])
        if row is None:
            continue
        # A multilingual voice can have a different preview for each language.
        local = next((v for v in voice.get("verified_languages") or []
                      if v.get("language") == code and v.get("preview_url")), {})
        native = voice.get("language") == code
        audio = local.get("preview_url") or (voice.get("preview_url") if native else None)
        row["audio"] = audio if audio and urlsplit(audio).scheme == "https" and urlsplit(audio).hostname else None
        row["accent"] = local.get("accent") or (voice.get("accent") if native else None)
        for field in ("gender", "description", "category"):
            row[field] = voice.get(field) or None


def match_catalog(groups, batch):
    for voice in batch:
        uid = voice["voice_id"]
        codes = {v.get("language") for v in voice.get("verified_languages") or []
                 if v.get("preview_url")}
        codes.add(voice.get("language"))
        for code in codes:
            if code in groups and uid in groups[code]:
                apply_metadata(code, groups[code], [voice])


def import_responses(groups, folder):
    """Process one page at a time, keeping only metadata for matching IDs."""
    found = False
    for path in sorted(folder.glob("*.json")):
        for voice in json.loads(path.read_text("utf-8"))["voices"]:
            found = True
            match_catalog(groups, [{**(voice.get("labels") or {}), **voice}])
    if not found:
        raise ValueError("Không có dữ liệu giọng trong thư mục phản hồi")


def fetch_page(params, key):
    req = Request("https://api.elevenlabs.io/v1/shared-voices?" + urlencode(params))
    req.add_unredirected_header("xi-api-key", key)
    for attempt in range(7):
        try:
            with urlopen(req, timeout=45) as response:
                return json.load(response)
        except HTTPError as exc:
            if attempt == 6 or exc.code not in {429, 500, 502, 503, 504}:
                raise
            delay = exc.headers.get("Retry-After", "")
            time.sleep(max(int(delay) if delay.isdigit() else 0, min(60, 8 * 2**attempt)))


def refresh_catalog(groups, key, language=None):
    # Fetch the full library once instead of downloading multilingual IDs 55 times.
    wanted = {uid for rows in groups.values() for uid in rows}
    seen = set()
    page = 0
    while True:
        params = dict(page=page, page_size=100)
        if language:
            params["language"] = language
        data = fetch_page(params, key)
        batch = data["voices"]
        ids = {voice["voice_id"] for voice in batch}
        if data.get("has_more") and not ids - seen:
            raise ValueError(f"API lặp trang {page}")
        seen.update(ids)
        match_catalog(groups, batch)
        if not data.get("has_more") or seen.issuperset(wanted):
            break
        page += 1


def refresh(code, rows, key):
    refresh_catalog({code: rows}, key, code)


def playable_only(groups, checks=None):
    """Keep verified URL pairs. Stop if any check is incomplete or transient."""
    kept = {}
    for code, rows in groups.items():
        urls = set()
        names = set()
        for uid, row in rows.items():
            audio = row.get("audio")
            if not audio:
                continue
            if checks is not None:
                result = checks.get(hashlib.sha256(audio.encode()).hexdigest())
                if result in {"404", "410", "format"}:
                    continue
                if result != "ok":
                    raise ValueError(f"Chưa xác minh audio {code}/{uid}: {result}")
            name = normalize_voice_name(row.get("name", uid)).casefold()
            if audio in urls or name in names:
                continue
            names.add(name)
            urls.add(audio)
            kept.setdefault(code, {})[uid] = row
    if not kept:
        raise ValueError("Chưa có audio hợp lệ, giữ nguyên danh mục")
    return kept


def write(groups, output):
    # Validate the entire import before replacing any language file.
    groups = {
        code: {uid: dict(row, name=normalize_voice_name(row["name"])) for uid, row in rows.items()}
        for code, rows in groups.items()
    }
    pages = output / "voices"
    pages.mkdir(parents=True, exist_ok=True)
    labels, ids = [], set()
    for code in sorted(groups, key=lambda c: (c != "vi", c != "en", c)):
        rows = groups[code]
        ids.update(rows)
        labels.append(dict(code=code, name=LABELS.get(code, code), count=len(rows)))
        _save(pages / f"{code}.json", {"voices": list(rows.values())})
    _save(output / "languages.json", labels)
    summary = dict(source="elevenlabs", uniqueCount=len(ids),
                   recordCount=sum(len(g) for g in groups.values()),
                   languageCount=len(labels), previewCount=sum(bool(r["audio"]) for g in groups.values() for r in g.values()))
    _save(output / "voices.json", summary)
    for path in pages.glob("*.json"):
        if path.stem not in groups and re.fullmatch("[a-z]{2,3}", path.stem):
            path.unlink()
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--responses", type=Path, help="Thư mục JSON trả về từ shared-voices")
    parser.add_argument("--sync", nargs="+", metavar="CODE", help="vi en ... hoặc all")
    parser.add_argument("--checks", type=Path, help="JSONL chứa cặp SHA-256 URL và kết quả kiểm tra audio")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    if args.output.resolve() in {OUTPUT.parent.resolve(), (OUTPUT.parent / "voices").resolve()}:
        parser.error("Không ghi đè kho offline")
    groups = read_cache(args.cache, args.output)
    if args.responses:
        import_responses(groups, args.responses)
    if args.sync:
        key = os.environ.get("ELEVENLABS_API_KEY")
        if not key:
            parser.error("Thiếu ELEVENLABS_API_KEY")
        if args.sync == ["all"]:
            refresh_catalog(groups, key)
        else:
            for code in dict.fromkeys(args.sync):
                if code not in groups:
                    parser.error(f"Không có ngôn ngữ {code}")
                refresh(code, groups[code], key)
    if args.checks or args.output.resolve() == OUTPUT.resolve():
        checks = None
        if args.checks:
            checks = dict(json.loads(line) for line in args.checks.read_text("utf-8").splitlines())
        groups = playable_only(groups, checks)
    print(write(groups, args.output))


if __name__ == "__main__":
    main()
