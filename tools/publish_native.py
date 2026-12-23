"""Build the local offline catalog from approved audio. Never pushes files."""

import argparse
import hashlib
import json
import math
import shutil
from collections import Counter

if __package__:
    from .prepare_elevenlabs import CACHE, LANGS, ROOT, entries
    from .voice_catalog import CATALOG_PATH, read_catalog, write_catalog
else:
    from prepare_elevenlabs import CACHE, LANGS, ROOT, entries
    from voice_catalog import CATALOG_PATH, read_catalog, write_catalog


def reject(meta, row):
    if meta.get("url") != row["audio"]:
        return "changed"
    if (
        meta.get("languageConfidence", 0) > 0.95
        and meta.get("detected") != row["language"]
    ):
        return "wrong_language"
    text = meta.get("script", "").strip()
    if not text or text.endswith(("…", "...")):
        return "incomplete"
    if meta["duration"] >= 19.79 and not meta.get("refined"):
        return "needs_trim"
    if not 1 <= meta["duration"] <= 20:
        return "duration"
    if (
        not all(math.isfinite(meta[k]) for k in ("compression", "logprob", "no_speech"))
        or meta["compression"] > 2.4
        or meta["logprob"] < -1
        or meta["no_speech"] > 0.6
    ):
        return "review"
    return None


def build(langs):
    rows = {r["id"]: r for r in read_catalog(CATALOG_PATH)}
    seen = {
        (r["language"], r["sha256"]): r["id"] for r in rows.values() if r.get("sha256")
    }
    skipped = {}
    quarantine = []
    ready = Counter()
    for uid, item in entries(langs):
        src = CACHE / (uid + ".mp3")
        info = src.with_suffix(".json")
        if not src.is_file() or not info.is_file():
            skipped[uid] = "missing"
            continue
        meta = json.loads(info.read_bytes())
        reason = reject(meta, item)
        if reason:
            old = rows.get(uid)
            if (
                old
                and old.get("source") == "elevenlabs"
                and old.get("sha256") == meta.get("sha256")
            ) and (
                reason in {"wrong_language", "review", "incomplete"}
                and "script" in meta
            ):
                del rows[uid]
                quarantine.append((ROOT / "audio" / src.name, meta["sha256"]))
            skipped[uid] = reason
            continue
        digest = hashlib.sha256(src.read_bytes()).hexdigest()
        if digest != meta["sha256"]:
            raise ValueError(f"Checksum mismatch: {uid}")
        code = item["language"]
        if seen.setdefault((code, digest), uid) != uid:
            skipped[uid] = "duplicate"
            continue
        dst = ROOT / "audio" / src.name
        if dst.exists() and hashlib.sha256(dst.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Refusing to replace a different recording: {uid}")
        if not dst.exists():
            tmp = dst.with_suffix(".mp3.tmp")
            shutil.copyfile(src, tmp)
            tmp.replace(dst)
        script = meta["script"].strip()
        if code == "vi" and "buổi sáng đẹp trời" in script and "bánh mì" in script:
            script = (
                script.replace("Tôi đi chỗ để mua", "Tôi đi chợ để mua")
                .replace("Tôi đi chờ để mua", "Tôi đi chợ để mua")
                .replace("đã miễn cười", "đã mỉm cười")
            )
        rows[uid] = dict(
            item,
            id=uid,
            audio="audio/" + dst.name,
            script=script,
            sha256=digest,
            scriptSource="whisper-large-v3-turbo",
            duration=meta["duration"],
            sizeKb=round(dst.stat().st_size / 1024),
        )
        ready[code] += 1
    if not ready:
        raise ValueError("No eligible recordings")
    write_catalog(CATALOG_PATH, list(rows.values()))
    for dst, digest in quarantine:
        if dst.is_file() and hashlib.sha256(dst.read_bytes()).hexdigest() == digest:
            folder = CACHE / "review-audio"
            folder.mkdir(exist_ok=True)
            dst.replace(folder / dst.name)
    (CACHE / "review.json").write_text(json.dumps(skipped, indent=2), encoding="utf-8")
    print("Ready", ready, "Skipped", Counter(skipped.values()), "Total", len(rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--languages", nargs="+", choices=LANGS, default=LANGS)
    args = parser.parse_args()
    build(args.languages)
