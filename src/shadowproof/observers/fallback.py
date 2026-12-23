"""OpenCV HSV heuristic scene classifier fallback."""

from pathlib import Path
import cv2
import numpy as np

from shadowproof.observers.schemas import SceneAnalysis


def analyze_scene_heuristic(image_path: Path) -> SceneAnalysis:
    """Classify lighting using pure computer vision (HSV analysis) without neural networks."""
    try:
        raw_buf = np.fromfile(str(image_path), dtype=np.uint8)
        bgr = cv2.imdecode(raw_buf, cv2.IMREAD_COLOR) if raw_buf.size else None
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

        h_sky = sky_hsv[:, :, 0]
        s_sky = sky_hsv[:, :, 1]
        v_sky_sub = sky_hsv[:, :, 2]

        blue_mask = (h_sky >= 90) & (h_sky <= 130) & (s_sky >= 40) & (v_sky_sub >= 120)
        blue_share = float(np.sum(blue_mask)) / float(sky_height * width)

        from typing import Literal
        tod: Literal["daylight", "twilight", "night", "unclear"]
        if v_all < 80:
            tod = "night"
        elif v_sky >= 150 and (blue_share >= 0.20 or v_all >= 130):
            tod = "daylight"
        elif 80 <= v_all < 130:
            tod = "twilight"
        else:
            tod = "unclear"

        sky_visible = blue_share >= 0.20 or v_sky >= 160

        return SceneAnalysis(
            time_of_day=tod,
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
