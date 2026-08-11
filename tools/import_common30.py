#!/usr/bin/env python3
"""Import locally downloaded "常用詞語30句" videos into recordings/.

The source folder is expected to contain sentence folders such as
`01_你好/01_你.mp4`.  This script copies every mp4 into the SignAvatar
recordings library with a stable `custom30_...` stem, extracts MediaPipe
recording JSON, and adds only missing glosses to `lexicon.json`.

Existing lexicon entries are intentionally not overwritten.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

from signavatar.lexicon import load_lexicon, save_lexicon


def _clean_numbered_name(stem: str) -> tuple[str, str]:
    match = re.match(r"^(\d+)[_ -]*(.+)$", stem)
    if match:
        order, label = match.groups()
    else:
        order, label = "00", stem
    # Repair accidental double extension such as "02_住mp4.mp4".
    label = re.sub(r"mp4$", "", label)
    label = label.strip().strip("_- ")
    return order.zfill(2), label


def _safe_part(text: str) -> str:
    text = text.strip()
    text = re.sub(r"[\\/:*?\"<>|]+", "_", text)
    text = re.sub(r"\s+", "_", text)
    return text or "untitled"


def iter_videos(source_dir: Path) -> list[dict]:
    items: list[dict] = []
    for path in sorted(source_dir.glob("*/*.mp4")):
        sent_order, sentence = _clean_numbered_name(path.parent.name)
        word_order, gloss = _clean_numbered_name(path.stem)
        stem = (
            f"custom30_{sent_order}_{_safe_part(sentence)}_"
            f"{word_order}_{_safe_part(gloss)}"
        )
        items.append(
            {
                "source": path,
                "sentence_order": sent_order,
                "sentence": sentence,
                "word_order": word_order,
                "gloss": gloss,
                "stem": stem,
            }
        )
    return items


def load_manifest(path: Path) -> dict:
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def save_manifest(path: Path, manifest: dict) -> None:
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")


def extract_one(
    video: Path,
    output: Path,
    label: str,
    include_pose: bool = True,
    include_face: bool = True,
) -> int:
    from signavatar.capture.extractor import extract

    rec = extract(
        video,
        output,
        label=label,
        include_pose=include_pose,
        include_face=include_face,
    )
    if rec is None:
        print("no frames")
        return 2
    print(f"saved {output}: {len(rec.frames)} frames, {rec.duration:.2f}s")
    return 0


def recording_duration(path: Path) -> float:
    data = json.loads(path.read_text(encoding="utf-8"))
    duration = data.get("duration")
    if duration is not None:
        return round(float(duration), 3)
    frames = data.get("frames") or []
    return round(float(frames[-1].get("timestamp", 0.0)), 3) if frames else 0.0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--extract-one", nargs=2, metavar=("VIDEO", "OUTPUT"))
    parser.add_argument("--label", default="")
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("--dir", default="recordings", type=Path)
    parser.add_argument(
        "--overwrite-lexicon",
        action="store_true",
        help="replace existing lexicon entries with the imported custom30 videos",
    )
    parser.add_argument(
        "--no-face",
        action="store_true",
        help="skip face blendshape extraction",
    )
    parser.add_argument(
        "--no-pose",
        action="store_true",
        help="skip pose extraction",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=300.0,
        help="seconds allowed per video before skipping it",
    )
    parser.add_argument(
        "--skip-over-mb",
        type=float,
        default=0.0,
        help="skip extraction for source videos larger than this many MB (0 = no limit)",
    )
    args = parser.parse_args()

    if args.extract_one:
        video, output = map(Path, args.extract_one)
        return extract_one(
            video,
            output,
            label=args.label,
            include_pose=not args.no_pose,
            include_face=not args.no_face,
        )

    source_dir = args.source_dir.expanduser()
    if not source_dir.is_dir():
        raise SystemExit(f"source folder not found: {source_dir}")

    dest_dir = args.dir
    dest_dir.mkdir(parents=True, exist_ok=True)
    videos = iter_videos(source_dir)
    videos.sort(key=lambda item: (item["source"].stat().st_size, item["source"].name))
    if not videos:
        raise SystemExit(f"no mp4 files found under {source_dir}")

    lex_path = dest_dir / "lexicon.json"
    lex = load_lexicon(lex_path)
    manifest_path = dest_dir / "custom30_manifest.json"
    manifest = load_manifest(manifest_path)

    label_counts = Counter(item["gloss"] for item in videos)
    first_stem_for_label: dict[str, str] = {}
    copied = skipped_video = extracted = skipped_json = added = overwritten = failed = 0

    print(f"source: {source_dir}", flush=True)
    print(f"videos: {len(videos)} files, {len(label_counts)} unique glosses", flush=True)
    print(f"output: {dest_dir}", flush=True)

    for idx, item in enumerate(videos, 1):
        source = item["source"]
        mp4_out = dest_dir / f"{item['stem']}.mp4"
        json_out = dest_dir / f"{item['stem']}.json"
        gloss = item["gloss"]

        size_mb = source.stat().st_size / 1024 / 1024
        print(f"[{idx}/{len(videos)}] {item['sentence']} / {gloss} ({size_mb:.1f} MB)", flush=True)

        if mp4_out.is_file():
            skipped_video += 1
        else:
            shutil.copy2(source, mp4_out)
            copied += 1

        rec = None
        if json_out.is_file():
            skipped_json += 1
        elif args.skip_over_mb and size_mb > args.skip_over_mb:
            print(f"  SKIP: larger than --skip-over-mb={args.skip_over_mb:.1f}", flush=True)
            failed += 1
            continue
        else:
            try:
                cmd = [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    "--extract-one",
                    str(mp4_out),
                    str(json_out),
                    "--label",
                    gloss,
                    "--timeout",
                    str(args.timeout),
                    ".",
                ]
                if args.no_pose:
                    cmd.append("--no-pose")
                if args.no_face:
                    cmd.append("--no-face")
                subprocess.run(
                    cmd,
                    check=True,
                    timeout=args.timeout,
                )
                extracted += 1
            except subprocess.TimeoutExpired:
                print(f"  TIMEOUT after {args.timeout:.0f}s; skipped JSON", flush=True)
                failed += 1
                continue
            except subprocess.CalledProcessError as exc:
                print(f"  FAILED: child exited {exc.returncode}", flush=True)
                failed += 1
                continue
            except Exception as exc:  # keep batch resumable
                print(f"  FAILED: {exc}", flush=True)
                failed += 1
                continue

        if json_out.is_file() and gloss not in first_stem_for_label:
            first_stem_for_label[gloss] = item["stem"]

        manifest[item["stem"]] = {
            "origin": str(source),
            "sentence": item["sentence"],
            "sentence_order": item["sentence_order"],
            "word_order": item["word_order"],
            "gloss": gloss,
            "recording": json_out.name,
            "video": mp4_out.name,
            "source": "custom30:常用詞語30句",
        }
        save_manifest(manifest_path, manifest)

    for gloss, stem in sorted(first_stem_for_label.items()):
        json_out = dest_dir / f"{stem}.json"
        if not json_out.is_file():
            continue
        duration = 0.0
        try:
            duration = recording_duration(json_out)
        except Exception:
            duration = 0.0
        entry = {
            "recording": json_out.name,
            "start": 0.0,
            "end": duration,
            "gloss": gloss,
            "source": "custom30:常用詞語30句",
            "system": "自訂手語",
        }
        if gloss in lex and not args.overwrite_lexicon:
            continue
        if gloss in lex:
            overwritten += 1
        else:
            added += 1
        lex[gloss] = entry

    save_lexicon(lex, lex_path)
    save_manifest(manifest_path, manifest)

    print(
        "done: "
        f"copied={copied}, skipped_video={skipped_video}, "
        f"extracted={extracted}, skipped_json={skipped_json}, "
        f"lexicon_added={added}, lexicon_overwritten={overwritten}, failed={failed}"
        ,
        flush=True,
    )
    print(f"lexicon: {lex_path} ({len(lex)} entries)", flush=True)
    print(f"manifest: {manifest_path} ({len(manifest)} videos)", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
