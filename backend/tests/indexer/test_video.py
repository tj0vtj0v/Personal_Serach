"""Tests for VideoKeyframeExtractor — EXTR-07."""
import math
import os
import tempfile
from unittest.mock import MagicMock, patch

import cv2
import numpy as np
import pytest
from PIL import Image

from app.indexer.video import VideoKeyframeExtractor


def _create_synthetic_video(path: str, duration_sec: int = 3, fps: int = 1) -> None:
    """Write a minimal MP4/AVI test video using cv2.VideoWriter."""
    fourcc = cv2.VideoWriter_fourcc(*"XVID")
    width, height = 64, 64
    writer = cv2.VideoWriter(path, fourcc, fps, (width, height))
    n_frames = duration_sec * fps
    for _ in range(n_frames):
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        writer.write(frame)
    writer.release()


def test_keyframe_count_short_clip():
    """extract_keyframes() returns >= 3 (PIL.Image, float) tuples for a 3-second clip."""
    with tempfile.NamedTemporaryFile(suffix=".avi", delete=False) as tmp:
        tmp_path = tmp.name
    try:
        _create_synthetic_video(tmp_path, duration_sec=3, fps=1)
        extractor = VideoKeyframeExtractor()
        result = extractor.extract_keyframes(tmp_path)
        assert len(result) >= 3, f"Expected >= 3 frames, got {len(result)}"
        for pil_img, ts in result:
            assert isinstance(pil_img, Image.Image), "Each item must have a PIL.Image"
            assert isinstance(ts, float), "Each item must have a float timestamp"
    finally:
        os.unlink(tmp_path)


def test_keyframe_skip_long_video():
    """extract_keyframes() returns [] for video longer than 600 seconds."""
    mock_cap = MagicMock()
    mock_cap.isOpened.return_value = True
    mock_cap.get.side_effect = lambda prop: {
        cv2.CAP_PROP_FPS: 30.0,
        cv2.CAP_PROP_FRAME_COUNT: 18001,  # 18001 / 30 = 600.03 sec
    }.get(prop, 0)

    with patch("cv2.VideoCapture", return_value=mock_cap):
        extractor = VideoKeyframeExtractor()
        result = extractor.extract_keyframes("/fake/long_video.mp4")

    assert result == [], f"Expected [], got {result}"
    mock_cap.release.assert_called_once()
