import pytest


@pytest.mark.skip(reason="Wave 0 stub — implement in 15-02")
def test_process_image_upserts_points():
    """EXTR-08: FacePipeline.process_image() detects faces and upserts 512-dim vectors to face_embeddings."""
    pass


@pytest.mark.skip(reason="Wave 0 stub — implement in 15-02")
def test_low_confidence_filtered():
    """EXTR-08: Faces with det_score < 0.5 are not upserted to Qdrant."""
    pass


@pytest.mark.skip(reason="Wave 0 stub — implement in 15-02")
def test_non_image_returns_empty():
    """EXTR-08: process_image() on a path that cv2 cannot read returns empty list gracefully."""
    pass


@pytest.mark.skip(reason="Wave 0 stub — implement in 15-02")
def test_reindex_preserves_person():
    """FACE-04: Re-indexing same image does not create a new person_id when existing person matches via ANN."""
    pass
