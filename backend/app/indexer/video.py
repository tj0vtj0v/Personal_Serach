"""VideoKeyframeExtractor — EXTR-07.

Extracts keyframes from video files using OpenCV.
Rules per REQUIREMENTS.md:
  - Min 3 frames per video
  - 1 frame per minute for clips up to 10 minutes
  - Skip (return []) for clips longer than 10 minutes (600 seconds)
"""
import math
import cv2
from PIL import Image

VIDEO_MAX_SECONDS: int = 600  # 10 minutes — REQUIREMENTS.md Out of Scope


class VideoKeyframeExtractor:
    """Extracts representative keyframes from a video file."""

    def extract_keyframes(self, video_path: str) -> list[tuple[Image.Image, float]]:
        """Return list of (PIL_image, timestamp_sec) for the video at video_path.

        Returns [] if the video duration exceeds VIDEO_MAX_SECONDS or cannot be opened.
        Guarantees at least 3 frames for any valid video within the duration limit.
        """
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return []

        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        # Guard against broken codec metadata (CAP_PROP_FRAME_COUNT is unreliable for some codecs)
        if fps <= 0:
            fps = 30.0
        duration_sec = total_frames / fps if total_frames > 0 else 0.0

        if duration_sec <= 0 or duration_sec > VIDEO_MAX_SECONDS:
            cap.release()
            return []

        # At least 3 frames; 1 per minute after the first 3
        n_frames = max(3, math.floor(duration_sec / 60))
        # Evenly spaced timestamps — use frame-index based spacing so we never seek
        # past the last frame (duration_sec is exclusive: last frame is at
        # (total_frames - 1) / fps).
        last_ts = (total_frames - 1) / fps if total_frames > 1 else 0.0
        if n_frames > 1:
            timestamps = [i * last_ts / (n_frames - 1) for i in range(n_frames)]
        else:
            timestamps = [0.0]

        frames: list[tuple[Image.Image, float]] = []
        for ts in timestamps:
            cap.set(cv2.CAP_PROP_POS_MSEC, ts * 1000)
            ret, frame = cap.read()
            if ret:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                frames.append((Image.fromarray(rgb), ts))
        cap.release()
        return frames
