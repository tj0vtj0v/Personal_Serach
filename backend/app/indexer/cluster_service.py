"""ClusteringService — HDBSCAN bulk face clustering (FACE-01).

Fetches all ArcFace embeddings from Qdrant face_embeddings, runs HDBSCAN with
precomputed cosine distance (metric='precomputed' avoids sklearn issue #28631),
creates/updates Person rows, and writes cluster assignments back to face_detections.

IMPORTANT: This is a bulk operation — NOT run on every index. Called via:
  - POST /api/faces/cluster (manual admin trigger)
  - Automatically after a full (non-incremental) source index run

Name preservation (FACE-04): If a cluster label maps to a set of vector_ids,
and any existing FaceDetection with those vector_ids has a person_id whose
Person.name is set, that Person row is reused (not recreated). This preserves
name assignments across re-cluster runs.
"""
import logging
from datetime import datetime

import numpy as np
from sklearn.cluster import HDBSCAN
from sqlalchemy.orm import Session
from qdrant_client import QdrantClient

from app.db.models import FaceDetection, Person

logger = logging.getLogger(__name__)

FACE_COLLECTION = "face_embeddings"


class ClusteringService:
    """Runs HDBSCAN clustering on all face_embeddings and updates persons table."""

    def run(self, session: Session, qdrant_client: QdrantClient) -> dict:
        """Execute bulk clustering. Returns stats dict with cluster/noise counts."""
        # 1. Fetch all embeddings from Qdrant
        points, _ = qdrant_client.scroll(
            collection_name=FACE_COLLECTION,
            with_vectors=True,
            with_payload=True,
            limit=10_000,
        )
        if len(points) < 2:
            return {"clusters": 0, "noise": len(points)}

        embeddings = np.array([p.vector for p in points])
        vector_ids = [str(p.id) for p in points]

        # 2. Compute precomputed cosine distance (avoids metric validation bug)
        cosine_dist = 1.0 - (embeddings @ embeddings.T)
        cosine_dist = np.clip(cosine_dist, 0.0, 2.0)

        # 3. Run HDBSCAN
        clusterer = HDBSCAN(
            min_cluster_size=3,
            metric="precomputed",
            cluster_selection_epsilon=0.0,
        )
        labels = clusterer.fit_predict(cosine_dist)

        # 4. Group vector_ids by cluster label
        cluster_groups: dict[int, list[str]] = {}
        for label, vid in zip(labels, vector_ids):
            if label == -1:
                continue
            cluster_groups.setdefault(int(label), []).append(vid)

        # 5. For each cluster, find or create a Person row (preserving existing names)
        now = datetime.utcnow()
        cluster_count = 0
        noise_count = int((labels == -1).sum())

        for label, vids in cluster_groups.items():
            # Try to reuse an existing Person from this cluster
            existing_person = None
            for vid in vids:
                det = session.query(FaceDetection).filter_by(vector_id=vid).first()
                if det and det.person_id is not None:
                    existing_person = session.get(Person, det.person_id)
                    if existing_person:
                        break

            if existing_person is None:
                existing_person = Person(created_at=now, updated_at=now)
                session.add(existing_person)
                session.flush()  # get person.id

            # 6. Assign all FaceDetections in this cluster to this person
            for vid in vids:
                det = session.query(FaceDetection).filter_by(vector_id=vid).first()
                if det:
                    det.person_id = existing_person.id

            cluster_count += 1

        session.commit()
        logger.info("Clustering complete: %d clusters, %d noise points", cluster_count, noise_count)
        return {"clusters": cluster_count, "noise": noise_count}
