"""Flag likely language mismatches among low-confidence local transcripts."""

import argparse
import json
from pathlib import Path

from prepare_elevenlabs import CACHE, LANGS, entries, save


def check(model_path, langs):
    import mlx.core as mx
    from mlx_whisper.audio import load_audio, log_mel_spectrogram, pad_or_trim
    from mlx_whisper.decoding import detect_language
    from mlx_whisper.load_models import load_model

    model = load_model(str(model_path), dtype=mx.float16)
    jobs = []
    for uid, row in entries(langs):
        path = CACHE / (uid + ".json")
        if not path.exists():
            continue
        info = json.loads(path.read_bytes())
        if info.get("logprob", 0) < -0.25 and "detected" not in info:
            jobs.append((path, info, row["language"]))
    for start in range(0, len(jobs), 8):
        batch = jobs[start : start + 8]
        mel = mx.stack(
            [
                log_mel_spectrogram(
                    pad_or_trim(load_audio(str(path.with_suffix(".mp3")))),
                    n_mels=model.dims.n_mels,
                )
                for path, _, _ in batch
            ]
        ).astype(mx.float16)
        _, probs = detect_language(model, mel)
        for (path, info, code), scores in zip(batch, probs, strict=True):
            language = max(scores, key=scores.get)
            info.update(
                detected=language, languageConfidence=round(float(scores[language]), 4)
            )
            save(path, info)
            if language != code and scores[language] > 0.95:
                print(path.stem, language, info["languageConfidence"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--languages", nargs="+", choices=LANGS, default=LANGS)
    args = parser.parse_args()
    check(args.model, args.languages)
