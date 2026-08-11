import importlib.util
import json
from pathlib import Path


def _load_importer():
    path = Path(__file__).parents[1] / "tools" / "import_common30.py"
    spec = importlib.util.spec_from_file_location("import_common30", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_recording_duration_falls_back_to_last_frame_timestamp(tmp_path):
    importer = _load_importer()
    recording = tmp_path / "clip.json"
    recording.write_text(
        json.dumps(
            {
                "fps": 30.0,
                "frames": [
                    {"index": 0, "timestamp": 0.0, "hands": []},
                    {"index": 1, "timestamp": 2.86667, "hands": []},
                ],
            }
        ),
        encoding="utf-8",
    )

    assert importer.recording_duration(recording) == 2.867


def test_recording_duration_prefers_top_level_duration(tmp_path):
    importer = _load_importer()
    recording = tmp_path / "clip.json"
    recording.write_text(
        json.dumps(
            {
                "duration": 1.23456,
                "frames": [{"index": 0, "timestamp": 9.0, "hands": []}],
            }
        ),
        encoding="utf-8",
    )

    assert importer.recording_duration(recording) == 1.235
