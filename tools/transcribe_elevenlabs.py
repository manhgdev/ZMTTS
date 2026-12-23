"""Batch transcription for local preparation only. Requires mlx-whisper and a local model."""

import argparse
import json
import time
from pathlib import Path

from prepare_elevenlabs import CACHE, LANGS, entries, save


def transcribe(model_path, langs, follow):
    import mlx.core as mx
    from mlx_whisper.audio import load_audio, log_mel_spectrogram, pad_or_trim
    from mlx_whisper.decoding import DecodingOptions, decode
    from mlx_whisper.load_models import load_model

    if not model_path.is_dir():
        raise ValueError("Local MLX model directory required")
    model = load_model(str(model_path), dtype=mx.float16)
    jobs = list(entries(langs))
    while True:
        waiting = []
        ready = {}
        for uid, row in jobs:
            meta = CACHE / (uid + ".json")
            if not meta.exists():
                waiting.append((uid, row))
                continue
            record = json.loads(meta.read_bytes())
            if record.get("url") != row["audio"]:
                waiting.append((uid, row))
                continue
            if "script" not in record:
                ready.setdefault(row["language"], []).append((meta, record))
        for language, items in ready.items():
            for start in range(0, len(items), 10):
                batch = items[start : start + 10]
                mel = mx.stack(
                    [
                        log_mel_spectrogram(
                            pad_or_trim(load_audio(str(path.with_suffix(".mp3")))),
                            n_mels=model.dims.n_mels,
                        )
                        for path, _ in batch
                    ]
                ).astype(mx.float16)
                results = decode(
                    model,
                    mel,
                    DecodingOptions(
                        language=language, without_timestamps=True, sample_len=160
                    ),
                )
                for (path, record), result in zip(batch, results, strict=True):
                    record.update(
                        script=result.text.strip(),
                        logprob=round(float(result.avg_logprob), 4),
                        compression=round(float(result.compression_ratio), 4),
                        no_speech=round(float(result.no_speech_prob), 4),
                    )
                    save(path, record)
                print(language, start + len(batch), len(items), flush=True)
        if (
            not follow
            or not waiting
            or (CACHE / "download.done").exists()
            and not ready
        ):
            return
        jobs = waiting
        time.sleep(4)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--follow", action="store_true")
    parser.add_argument("--languages", nargs="+", choices=LANGS, default=LANGS)
    args = parser.parse_args()
    transcribe(args.model, args.languages, args.follow)
