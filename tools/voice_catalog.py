"""Định dạng chung cho mọi nguồn giọng trong data/voices.json."""
import json
import unicodedata
from pathlib import Path

CATALOG_PATH = Path(__file__).resolve().parents[1] / "data" / "voices.json"
LANG_MAP = {
    row["code"]: row["name"]
    for row in json.loads(CATALOG_PATH.with_name("languages.json").read_text(encoding="utf-8"))
}

FIELDS = (
    "id", "name", "language", "audio", "duration", "sizeKb", "script", "source",
    "saydiId", "gender", "age", "accent", "locale", "category", "useCase", "description",
)


def normalize_voice_name(value: str) -> str:
    """Keep one name in the source language, without changing the ID or transcript."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Tên giọng phải là chuỗi có nội dung")
    return unicodedata.normalize("NFC", " ".join(value.split()))


def read_catalog(path: Path) -> list[dict]:
    """Luôn đọc bản đầy đủ khi cập nhật, không dùng các hàng rút gọn."""
    index = json.loads(path.read_text(encoding="utf-8"))
    if "languageNames" not in index:
        return index["voices"]
    rows = {}
    for code in index["languageNames"]:
        part = path.parent / "voices" / f"{code}.json"
        for row in json.loads(part.read_text(encoding="utf-8"))["voices"]:
            rows[row["id"]] = row
    return [rows[item["id"]] for item in index["voices"]]


def _save(path: Path, data) -> None:
    temp = path.with_suffix(".json.tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    temp.replace(path)


def write_catalog(path: Path, voices: list[dict]) -> None:
    rows = []
    seen = set()
    for voice in voices:
        if not all(voice.get(key) for key in ("id", "name", "language", "audio", "source")):
            raise ValueError(f"Thiếu dữ liệu giọng: {voice.get('id')}")
        if voice["language"] not in LANG_MAP:
            raise ValueError(f"Mã ngôn ngữ chưa có trong languages.json: {voice['language']}")
        if voice["id"] in seen:
            raise ValueError(f"ID giọng trùng: {voice['id']}")
        seen.add(voice["id"])
        record = {key: voice.get(key) for key in FIELDS}
        record["name"] = normalize_voice_name(voice["name"])
        for key in ("providerId", "sha256", "scriptSource"):
            if voice.get(key):
                record[key] = voice[key]
        rows.append(record)
    if not rows:
        raise ValueError("Danh sách giọng trống")
    folder = path.parent / "voices"
    folder.mkdir(parents=True, exist_ok=True)
    groups = {code: [] for code in LANG_MAP}
    summaries = []
    for row in rows:
        groups[row["language"]].append(row)
        summary = {k: row[k] for k in ("id", "name", "language", "audio", "duration", "source", "gender")}
        for key in ("providerId", "sha256"):
            if key in row:
                summary[key] = row[key]
        if not row["script"]:
            summary["hasScript"] = False
        summaries.append(summary)
    labels = []
    for code, group in groups.items():
        _save(folder / f"{code}.json", {"voices": group})
        labels.append({"code": code, "name": LANG_MAP[code], "count": len(group)})
    _save(path.with_name("languages.json"), labels)
    _save(path, {"languageNames": LANG_MAP, "voices": summaries})
