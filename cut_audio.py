#!/usr/bin/env python3
"""Trim the range-named source audio files into standalone MP3 clips.

A filename such as ``17 sec to 65 sec.mpeg`` means "keep seconds 17 through
65" and produces ``cuts/17 sec to 65 sec.mp3`` (48 seconds long).

The original files are never modified. Requires ffmpeg on PATH; if ffmpeg is
not installed, ``pip install imageio-ffmpeg`` also works.
"""

from __future__ import annotations

import csv
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "cuts"
MANIFEST = OUT_DIR / "manifest.csv"
ARCHIVE = ROOT / "audio_cuts.zip"
AUDIO_EXTS = {
    ".aac",
    ".flac",
    ".m4a",
    ".mp3",
    ".mp4",
    ".mpeg",
    ".ogg",
    ".opus",
    ".wav",
    ".webm",
}

# Matches: "0 sec to 50 sec", "0 to 44 sec", "7 sec to 44 sec", "17-65 sec", ...
RANGE_RE = re.compile(
    r"^\s*(\d+)\s*(?:sec(?:ond)?s?|s)?\s*(?:to|-)\s*(\d+)\s*"
    r"(?:sec(?:ond)?s?|s)?\s*$",
    re.IGNORECASE,
)


def find_ffmpeg() -> str:
    executable = shutil.which("ffmpeg")
    if executable:
        return executable
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError as exc:
        raise SystemExit(
            "ffmpeg not found. Install ffmpeg or run: pip install imageio-ffmpeg"
        ) from exc


def parse_range(stem: str) -> tuple[int, int] | None:
    match = RANGE_RE.fullmatch(stem)
    if not match:
        return None
    start, end = (int(value) for value in match.groups())
    if end <= start:
        raise ValueError(f"Invalid range in filename: {stem!r}")
    return start, end


def main() -> None:
    ffmpeg = find_ffmpeg()
    OUT_DIR.mkdir(exist_ok=True)

    jobs: list[tuple[Path, int, int, Path]] = []
    for source in sorted(ROOT.iterdir()):
        if not source.is_file() or source.suffix.lower() not in AUDIO_EXTS:
            continue
        parsed = parse_range(source.stem)
        if parsed is None:
            continue
        start, end = parsed
        jobs.append((source, start, end, OUT_DIR / f"{source.stem}.mp3"))

    if not jobs:
        raise SystemExit("No range-named audio files found in the repository root.")

    for source, start, end, output in jobs:
        duration = end - start
        command = [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-ss",
            str(start),
            "-i",
            str(source),
            "-map",
            "0:a:0",
            "-vn",
            "-t",
            str(duration),
            "-c:a",
            "libmp3lame",
            "-q:a",
            "2",
            "-ar",
            "44100",
            "-ac",
            "2",
            "-map_metadata",
            "-1",
            str(output),
        ]
        print(f"{source.name}: {start}-{end}s -> {output.relative_to(ROOT)}")
        subprocess.run(command, check=True)

    with MANIFEST.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            ["source", "start_seconds", "end_seconds", "clip_seconds", "output"]
        )
        for source, start, end, output in jobs:
            writer.writerow(
                [
                    source.name,
                    start,
                    end,
                    end - start,
                    str(output.relative_to(ROOT)),
                ]
            )

    with zipfile.ZipFile(ARCHIVE, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.write(MANIFEST, arcname="cuts/manifest.csv")
        for _, _, _, output in jobs:
            archive.write(output, arcname=f"cuts/{output.name}")

    print(f"Wrote {len(jobs)} clips, {MANIFEST.relative_to(ROOT)}, and {ARCHIVE.name}")


if __name__ == "__main__":
    main()
