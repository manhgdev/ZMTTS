"""Re-cut capped references at a pause and re-decode with timestamp prediction."""

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

from prepare_elevenlabs import CACHE, LANGS, entries, save


def trim(path, info):
    mp3 = path.with_suffix(".mp3")
    result = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-i",
            str(mp3),
            "-af",
            "silencedetect=n=-33dB:d=0.12",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        check=True,
    )
    points = [
        float(x)
        for x in re.findall(r"silence_start: ([0-9.]+)", result.stderr.decode())
    ]
    cuts = [x for x in points if 5 <= x <= 14]
    if not cuts:
        cuts = [x for x in points if 3 <= x <= 19]
    if not cuts:
        return
    end = max(cuts) + 0.06
    tmp = mp3.with_suffix(".cut.mp3")
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(mp3),
            "-t",
            str(end),
            "-map_metadata",
            "-1",
            "-c:a",
            "copy",
            str(tmp),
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
                str(tmp),
            ]
        )
    )
    info.update(
        duration=round(duration, 3), sha256=hashlib.sha256(tmp.read_bytes()).hexdigest()
    )
    tmp.replace(mp3)


def refine(model_path, langs):
    import mlx.core as mx
    from mlx_whisper.audio import load_audio, log_mel_spectrogram, pad_or_trim
    from mlx_whisper.decoding import DecodingOptions, decode
    from mlx_whisper.load_models import load_model

    model = load_model(str(model_path), dtype=mx.float16)
    for code in langs:
        jobs = []
        for uid, row in entries([code]):
            path = CACHE / (uid + ".json")
            if not path.is_file():
                continue
            info = json.loads(path.read_bytes())
            if "script" not in info or info.get("refined"):
                continue
            if (
                info["duration"] >= 19.79
                or info["compression"] > 2.4
                or info["logprob"] < -1
                or info["no_speech"] > 0.6
                or not info["script"]
                or info["script"].endswith(("…", "..."))
            ):
                if info["duration"] >= 19.79:
                    trim(path, info)
                jobs.append((path, info))
        for start in range(0, len(jobs), 8):
            batch = jobs[start : start + 8]
            mel = mx.stack(
                [
                    log_mel_spectrogram(
                        pad_or_trim(load_audio(str(path.with_suffix(".mp3")))),
                        n_mels=model.dims.n_mels,
                    )
                    for path, _ in batch
                ]
            ).astype(mx.float16)
            results = decode(model, mel, DecodingOptions(language=code, sample_len=180))
            for (path, info), result in zip(batch, results, strict=True):
                info.update(
                    script=result.text.strip(),
                    logprob=round(float(result.avg_logprob), 4),
                    compression=round(float(result.compression_ratio), 4),
                    no_speech=round(float(result.no_speech_prob), 4),
                    refined=True,
                )
                save(path, info)
        print(code, len(jobs), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--languages", nargs="+", choices=LANGS, default=LANGS)
    args = parser.parse_args()
    refine(args.model, args.languages)
