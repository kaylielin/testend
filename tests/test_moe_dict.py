"""教育部常用手語辭典 API client (injected transport, no network)."""

from signavatar.moe_dict import fetch_all_words, fetch_categories, fetch_entries

CATEGORIES = [
    {"key": "vocabulary/01", "title": "數字、日期", "description": "時間、年、月、週、日"},
    {"key": "vocabulary/02", "title": "生活用語", "description": ""},
]

ENTRIES_01 = [
    {
        "key": "vocabulary/01/0001",
        "title": "一兆",
        "description": "a million million",
        "isCommon": False,
        "isAdvance": True,
        "youtubeKey": "xwMfBmrP8WE?rel=0",
    },
    {
        "key": "vocabulary/01/0002",
        "title": "今天",
        "description": "today",
        "isCommon": True,
        "isAdvance": False,
        "youtubeKey": "abcDEF12345",
    },
    {
        "key": "vocabulary/01/0003",
        "title": "無影片",
        "description": "",
        "isCommon": True,
        "isAdvance": False,
        "youtubeKey": None,
    },
]


def _fake_fetch(path):
    if path.endswith("type=vocabulary"):
        return CATEGORIES
    if "vocabulary%2F01" in path:
        return ENTRIES_01
    return []


def test_fetch_categories():
    cats = fetch_categories(fetch=_fake_fetch)
    assert cats[0]["key"] == "vocabulary/01"


def test_fetch_entries_strips_youtube_suffix_and_skips_no_video():
    entries = fetch_entries("vocabulary/01", fetch=_fake_fetch)
    assert len(entries) == 2  # 無影片 skipped
    assert entries[0]["youtube_id"] == "xwMfBmrP8WE"
    assert entries[0]["word"] == "一兆"
    assert entries[1]["is_common"] is True


def test_fetch_all_words_maps_word_to_entry():
    words = fetch_all_words(fetch=_fake_fetch)
    assert words["今天"]["youtube_id"] == "abcDEF12345"
    assert words["今天"]["category"] == "數字、日期"
    assert words["一兆"]["key"] == "vocabulary/01/0001"


def test_fetch_all_words_prefers_common_on_duplicate():
    def dup_fetch(path):
        if path.endswith("type=vocabulary"):
            return CATEGORIES
        if "vocabulary%2F01" in path:
            return [ENTRIES_01[0]]
        if "vocabulary%2F02" in path:
            return [dict(ENTRIES_01[0], key="vocabulary/02/0009", isCommon=True)]
        return []

    words = fetch_all_words(fetch=dup_fetch)
    assert words["一兆"]["key"] == "vocabulary/02/0009"  # isCommon wins
