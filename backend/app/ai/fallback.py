"""OpenCV HSV heuristic scene classifier fallback."""

from pathlib import Path
from typing import Any
import cv2
import numpy as np

from app.ai.schemas import SceneAnalysis


def analyze_scene_heuristic(image_path: Path) -> SceneAnalysis:
    """Classify lighting using pure computer vision (HSV analysis) without neural networks.
    
    Heuristic rules:
    - Sky is defined as the top 35% of rows.
    - v_sky and v_all are mean V channel values.
    - blue is the proportion of sky pixels with H in [90, 130], S >= 40, and V >= 120.
    
    Decision order:
    1. night if v_all < 80
    2. daylight if v_sky >= 150 and (blue >= 0.20 or v_all >= 130)
    3. twilight if 80 <= v_all < 130
    4. else unclear
    """
    try:
        bgr = cv2.imread(str(image_path))
        if bgr is None:
            return SceneAnalysis(
                time_of_day="unclear",
                sky_visible=False,
                hard_shadows_visible=None,
                artificial_lighting=False,
                confidence=0.5,
                notes="Could not open image for heuristic analysis",
            )

        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
        height, width, _ = hsv.shape
        sky_height = max(1, int(height * 0.35))

        v_channel = hsv[:, :, 2]
        v_all = float(np.mean(v_channel))

        sky_hsv = hsv[:sky_height, :, :]
        v_sky = float(np.mean(sky_hsv[:, :, 2]))

        # Blue sky detection: H: 90..130, S >= 40, V >= 120
        h_sky = sky_hsv[:, :, 0]
        s_sky = sky_hsv[:, :, 1]
        v_sky_sub = sky_hsv[:, :, 2]

        blue_mask = (h_sky >= 90) & (h_sky <= 130) & (s_sky >= 40) & (v_sky_sub >= 120)
        blue_share = float(np.sum(blue_mask)) / float(sky_height * width)

        # Decision tree
        if v_all < 80:
            time_of_day = "night"
        elif v_sky >= 150 and (blue_share >= 0.20 or v_all >= 130):
            time_of_day = "daylight"
        elif 80 <= v_all < 130:
            time_of_day = "twilight"
        else:
            time_of_day = "unclear"

        sky_visible = blue_share >= 0.20 or v_sky >= 160

        return SceneAnalysis(
            time_of_day=time_of_day,
            sky_visible=sky_visible,
            hard_shadows_visible=None,
            artificial_lighting=False,
            vehicles_visible=0,
            truck_state="unclear",
            visible_text=[],
            confidence=0.6,
            notes=f"Heuristic HSV read: v_all={v_all:.1f}, v_sky={v_sky:.1f}, blue={blue_share:.2f}",
        )
    except Exception as e:
        return SceneAnalysis(
            time_of_day="unclear",
            sky_visible=False,
            hard_shadows_visible=None,
            artificial_lighting=False,
            confidence=0.5,
            notes=f"Heuristic error: {e}",
        )
