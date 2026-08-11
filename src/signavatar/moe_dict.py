"""教育部常用手語辭典 (special.moe.gov.tw/signlanguage) API client.

Open unauthenticated JSON API (14 vocabulary categories, ~15,770 entries,
each with a YouTube video key). Word metadata is reusable under the site's
政府網站資料開放宣告 (attribution required). NOTE: this dictionary skews
文法手語 (signed Mandarin) — entries ingested into the lexicon must carry
`system: 文法手語` so they stay distinguishable from natural-TSL entries.

Network entry points take an injectable transport; tests never hit the API.
"""

from __future__ import annotations

import json
import urllib.request
from collections.abc import Callable
from urllib.parse import quote

BASE_URL = "https://special.moe.gov.tw"
_TIMEOUT_S = 60


def _get_json(path: str) -> list:
    with urllib.request.urlopen(BASE_URL + path, timeout=_TIMEOUT_S) as res:
        return json.loads(res.read())


def fetch_categories(fetch: Callable[[str], list] = _get_json) -> list[dict]:
    return fetch("/signlanguage/api/contentTypes?type=vocabulary")


def fetch_entries(category_key: str, fetch: Callable[[str], list] = _get_json) -> list[dict]:
    """Entries of one category; entries without a video are skipped and the
    youtubeKey embed suffix (?rel=0) is stripped to a bare video id."""
    raw = fetch(f"/signlanguage/api/contentTypes?type={quote(category_key, safe='')}")
    entries = []
    for e in raw:
        key = e.get("youtubeKey")
        if not key:
            continue
        entries.append(
            {
                "key": e["key"],
                "word": e["title"],
                "description": e.get("description") or "",
                "youtube_id": key.split("?")[0],
                "is_common": bool(e.get("isCommon")),
                "is_advance": bool(e.get("isAdvance")),
            }
        )
    return entries


def download_youtube(url_or_id: str, dest):
    """Download a YouTube video via yt-dlp (installed as a uv tool)."""
    import shutil
    import subprocess

    if dest.is_file():
        return dest
    exe = shutil.which("yt-dlp")
    if not exe:
        raise RuntimeError("yt-dlp not found — install with `uv tool install yt-dlp`")
    url = (
        url_or_id
        if url_or_id.startswith("http")
        else f"https://www.youtube.com/watch?v={url_or_id}"
    )
    subprocess.run(
        [exe, "-f", "mp4[height<=720]/best[height<=720]/best", "-o", str(dest), url],
        check=True,
        capture_output=True,
        text=True,
        timeout=600,
    )
    return dest


def fetch_all_words(fetch: Callable[[str], list] = _get_json) -> dict[str, dict]:
    """word → entry across all categories; on duplicates a common (常用)
    entry replaces a non-common one, otherwise first wins."""
    words: dict[str, dict] = {}
    for cat in fetch_categories(fetch=fetch):
        for entry in fetch_entries(cat["key"], fetch=fetch):
            entry["category"] = cat["title"]
            existing = words.get(entry["word"])
            if existing is None or (entry["is_common"] and not existing["is_common"]):
                words[entry["word"]] = entry
    return words
