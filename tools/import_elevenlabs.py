"""Import a language cache and optionally refresh matching ElevenLabs metadata."""
import argparse
import json
import os
import re
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

if __package__:
    from .voice_catalog import LANG_MAP, _save
else:
    from voice_catalog import LANG_MAP, _save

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
            uid, name = item["id"], item["name"].strip()
            if not re.fullmatch("[a-zA-Z0-9]{20}", uid) or not name:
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


def refresh(code, rows, key):
    page = 0
    seen = set()
    while True:
        params = urlencode(dict(language=code, page=page, page_size=30))
        req = Request("https://api.elevenlabs.io/v1/shared-voices?" + params)
        req.add_unredirected_header("xi-api-key", key)
        with urlopen(req, timeout=30) as response:
            data = json.load(response)
        batch = data["voices"]
        ids = {voice["voice_id"] for voice in batch}
        if data.get("has_more") and not ids - seen:
            raise ValueError(f"API lặp trang {page} ({code})")
        seen.update(ids)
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
        if not data.get("has_more") or seen.issuperset(rows):
            break
        page += 1


def write(groups, output):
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
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--sync", nargs="+", metavar="CODE", help="vi en ... hoặc all")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    if args.output.resolve() in {OUTPUT.parent.resolve(), (OUTPUT.parent / "voices").resolve()}:
        parser.error("Không ghi đè kho offline")
    groups = read_cache(args.cache, args.output)
    if args.sync:
        key = os.environ.get("ELEVENLABS_API_KEY")
        if not key:
            parser.error("Thiếu ELEVENLABS_API_KEY")
        for code in (groups if args.sync == ["all"] else dict.fromkeys(args.sync)):
            if code not in groups:
                parser.error(f"Không có ngôn ngữ {code}")
            refresh(code, groups[code], key)
    print(write(groups, args.output))


if __name__ == "__main__":
    main()
