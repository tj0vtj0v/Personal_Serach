import pytest


@pytest.mark.skip(reason="Wave 0 stub — implement in 15-05")
def test_list_persons():
    """FACE-02: GET /api/faces returns list of Person clusters with detection count and cover thumbnail."""
    pass


@pytest.mark.skip(reason="Wave 0 stub — implement in 15-05")
def test_assign_name():
    """FACE-02: PATCH /api/faces/{person_id}/name assigns name to person and returns updated person."""
    pass


@pytest.mark.skip(reason="Wave 0 stub — implement in 15-05")
def test_confirm_detection():
    """FACE-02: POST /api/faces/detections/{id}/confirm sets confirmed=1 on the face_detection row."""
    pass


@pytest.mark.skip(reason="Wave 0 stub — implement in 15-05")
def test_upload_search():
    """QURY-08: POST /api/faces/search/upload extracts embedding via InsightFace and queries Qdrant."""
    pass


@pytest.mark.skip(reason="Wave 0 stub — implement in 15-05")
def test_name_search_endpoint():
    """QURY-07: GET /api/faces/search?name=Alice returns FaceSearchResponse list."""
    pass
