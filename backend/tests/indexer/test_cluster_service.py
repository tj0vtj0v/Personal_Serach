import pytest


@pytest.mark.skip(reason="Wave 0 stub — implement in 15-03")
def test_clustering_assigns_persons():
    """FACE-01: ClusteringService.run() creates Person rows for each HDBSCAN cluster label >= 0."""
    pass


@pytest.mark.skip(reason="Wave 0 stub — implement in 15-03")
def test_noise_no_person():
    """FACE-01: Face embeddings with HDBSCAN label -1 (noise) do not create or update Person rows."""
    pass


@pytest.mark.skip(reason="Wave 0 stub — implement in 15-03")
def test_named_person_preserved_after_recluster():
    """FACE-04: A Person row with name set retains its name after ClusteringService re-runs."""
    pass
