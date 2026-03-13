"""Wave 0 stubs for CLIPPipeline — EXTR-06, EXTR-07. Skipped until Phase 14 Plan 02."""
import pytest


@pytest.mark.skip(reason="Wave 0 stub — CLIPPipeline not yet implemented")
def test_upsert_image():
    """CLIPPipeline.upsert_image() embeds image file and upserts to image_clips collection."""
    pass


@pytest.mark.skip(reason="Wave 0 stub — CLIPPipeline not yet implemented")
def test_upsert_extracted_image():
    """CLIPPipeline.upsert_extracted_image() handles ImageItem bytes via temp file."""
    pass


@pytest.mark.skip(reason="Wave 0 stub — CLIPPipeline not yet implemented")
def test_upsert_video_keyframes():
    """CLIPPipeline.upsert_video_keyframes() embeds and upserts each keyframe."""
    pass
