"""Unit tests for the OpenCV HSV heuristic scene classifier."""

from pathlib import Path
import tempfile
import cv2
import numpy as np
from PIL import Image

from app.ai.fallback import analyze_scene_heuristic


def test_heuristic_daylight_night_twilight():
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)

        # 1. Daylight image: bright blue sky top 35%, moderate ground
        arr_day = np.zeros((480, 640, 3), dtype=np.uint8)
        # BGR blue sky: B=220, G=180, R=100
        arr_day[:200, :] = [220, 180, 100]
        # ground: B=80, G=140, R=80
        arr_day[200:, :] = [80, 140, 80]
        day_file = tmp_path / "day.jpg"
        Image.fromarray(cv2.cvtColor(arr_day, cv2.COLOR_BGR2RGB)).save(day_file)

        res_day = analyze_scene_heuristic(day_file)
        assert res_day.time_of_day == "daylight"
        assert res_day.sky_visible is True
        assert res_day.confidence == 0.6
        assert res_day.hard_shadows_visible is None  # Heuristic never declares hard shadows

        # 2. Night image: very dark across all pixels (V < 80)
        arr_night = np.full((480, 640, 3), 30, dtype=np.uint8)
        night_file = tmp_path / "night.jpg"
        Image.fromarray(cv2.cvtColor(arr_night, cv2.COLOR_BGR2RGB)).save(night_file)

        res_night = analyze_scene_heuristic(night_file)
        assert res_night.time_of_day == "night"
        assert res_night.confidence == 0.6

        # 3. Twilight image: mid-level illumination (80 <= V < 130)
        arr_twilight = np.full((480, 640, 3), 105, dtype=np.uint8)
        twilight_file = tmp_path / "twilight.jpg"
        Image.fromarray(cv2.cvtColor(arr_twilight, cv2.COLOR_BGR2RGB)).save(twilight_file)

        res_twilight = analyze_scene_heuristic(twilight_file)
        assert res_twilight.time_of_day == "twilight"
