from __future__ import annotations

import importlib
import sys
import site
import time
import urllib.request
from pathlib import Path

import numpy as np


MODEL_URLS = {
    "hand": "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task",
    "pose": "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task",
    "face": "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task",
    "holistic": "https://storage.googleapis.com/mediapipe-models/holistic_landmarker/holistic_landmarker/float16/latest/holistic_landmarker.task",
}


def _path_has_shadow_mediapipe(path_entry: str) -> bool:
    path = Path.cwd() if path_entry == "" else Path(path_entry)
    mp_init = path / "mediapipe" / "__init__.py"
    return mp_init.is_file() and "site-packages" not in str(mp_init)


def prepare_mediapipe_imports():
    """Load the real pip-installed MediaPipe package, not a local folder shadow."""
    user_site = site.getusersitepackages()
    if user_site not in sys.path:
        sys.path.insert(0, user_site)

    sys.path[:] = [
        path for path in sys.path
        if not _path_has_shadow_mediapipe(path)
    ]

    loaded = sys.modules.get("mediapipe")
    loaded_file = getattr(loaded, "__file__", "") if loaded else ""
    if loaded and "site-packages" not in loaded_file:
        for name in list(sys.modules):
            if name == "mediapipe" or name.startswith("mediapipe."):
                del sys.modules[name]

    return importlib.import_module("mediapipe")


mp = prepare_mediapipe_imports()
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision
from mediapipe.tasks.python.vision import drawing_styles, drawing_utils


def get_model_path(model_name: str) -> str:
    model_dir = Path(__file__).resolve().parents[1] / "models"
    model_dir.mkdir(parents=True, exist_ok=True)
    url = MODEL_URLS[model_name]
    path = model_dir / Path(url).name
    if not path.is_file() or path.stat().st_size == 0:
        urllib.request.urlretrieve(url, path)
    return str(path)


def landmark_array(landmark_list):
    landmarks = getattr(landmark_list, "landmark", landmark_list)
    return [[idx, [landmark.x, landmark.y, landmark.z]] for idx, landmark in enumerate(landmarks)]


class TaskProcessor:
    def __init__(self, landmarker):
        self.landmarker = landmarker
        self._start_time = time.monotonic()
        self._last_timestamp_ms = -1

    def process(self, frame):
        image = mp.Image(
            image_format=mp.ImageFormat.SRGB,
            data=np.ascontiguousarray(frame),
        )
        detect_for_video = getattr(self.landmarker, "detect_for_video", None)
        if detect_for_video is None:
            return self.landmarker.detect(image)

        timestamp_ms = int((time.monotonic() - self._start_time) * 1000)
        if timestamp_ms <= self._last_timestamp_ms:
            timestamp_ms = self._last_timestamp_ms + 1
        self._last_timestamp_ms = timestamp_ms
        return detect_for_video(image, timestamp_ms)

    def close(self):
        close = getattr(self.landmarker, "close", None)
        if close is not None:
            close()


def close_processor(processor):
    if processor is not None:
        processor.close()
