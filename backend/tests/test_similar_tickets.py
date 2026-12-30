import json
from pathlib import Path
import sys
import types
from unittest.mock import MagicMock

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.security import get_current_active_user
from app.main import create_app
from app.models.user import User
from app.services.ml.similar_ticket_retriever import (
    DEFAULT_RETRIEVAL_MODEL,
    RetrievalArtifactLoadError,
    RetrievalArtifactNotFoundError,
    SimilarTicketRetrieverService,
    get_similar_ticket_retriever,
    reset_similar_ticket_retriever,
)


def _install_fake_sentence_transformer(
    monkeypatch: pytest.MonkeyPatch,
    *,
    query_vector: list[float],
    load_error: Exception | None = None,
    encode_error: Exception | None = None,
) -> MagicMock:
    fake_module = types.ModuleType("sentence_transformers")

    class _FakeEncoder:
        def encode(self, texts: list[str], **_kwargs) -> np.ndarray:
            if encode_error is not None:
                raise encode_error
            return np.asarray([query_vector for _ in texts], dtype=np.float32)

    if load_error is not None:
        loader = MagicMock(side_effect=load_error)
    else:
        loader = MagicMock(return_value=_FakeEncoder())

    fake_module.SentenceTransformer = loader  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "sentence_transformers", fake_module)
    return loader


@pytest.fixture
def sample_artifacts(tmp_path: Path) -> tuple[Path, Path]:
    records = [
        {
            "record_id": 10,
            "subject": "Unrelated HR question",
            "body": "Requesting vacation balance details.",
            "queue": "Human Resources",
            "priority": "low",
            "language": "en",
            "resolution": "Check the HR portal.",
        },
        {
            "record_id": 25,
            "subject": "Duplicate invoice charge",
            "body": "I was charged twice for my subscription.",
            "queue": "Billing and Payments",
            "priority": "high",
            "language": "en",
            "resolution": "Issued a refund for the duplicate charge.",
        },
        {
            "record_id": 42,
            "subject": "Billing refund inquiry",
            "body": "Need assistance with an invoice refund.",
            "queue": "Billing and Payments",
            "priority": "medium",
            "language": "en",
            "resolution": None,
        },
    ]
    # Vectors in 3D so cosine similarities with [1, 0, 0] are exact and known:
    # record 10 -> 0.0, record 25 -> 1.0, record 42 -> 0.8
    embeddings = np.asarray(
        [
            [0.0, 1.0, 0.0],
            [1.0, 0.0, 0.0],
            [0.8, 0.6, 0.0],
        ],
        dtype=np.float32,
    )
    records_path = tmp_path / "retrieval_records.json"
    embeddings_path = tmp_path / "ticket_embeddings.npy"
    records_path.write_text(json.dumps(records), encoding="utf-8")
    np.save(embeddings_path, embeddings)
    return records_path, embeddings_path


def _fake_agent() -> User:
    return User(
        id=1,
        full_name="Test Support Agent",
        email="agent@example.com",
        role="agent",
        is_active=True,
    )


def _create_authed_app() -> object:
    test_app = create_app()
    test_app.dependency_overrides[get_current_active_user] = _fake_agent
    return test_app


@pytest.fixture(autouse=True)
def _reset_cached_retriever() -> None:
    reset_similar_ticket_retriever()
    yield
    reset_similar_ticket_retriever()


def test_default_retrieval_paths_resolve_relative_to_repo_root(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("RETRIEVAL_RECORDS_PATH", raising=False)
    monkeypatch.delenv("RETRIEVAL_EMBEDDINGS_PATH", raising=False)
    get_settings.cache_clear()
    try:
        settings = get_settings()
        assert settings.resolved_retrieval_records_path.parts[-3:] == (
            "artifacts",
            "retrieval",
            "retrieval_records.json",
        )
        assert settings.resolved_retrieval_embeddings_path.parts[-3:] == (
            "artifacts",
            "retrieval",
            "ticket_embeddings.npy",
        )
    finally:
        get_settings.cache_clear()


def test_successful_retrieval_ranking_and_response_structure(
    monkeypatch: pytest.MonkeyPatch,
    sample_artifacts: tuple[Path, Path],
) -> None:
    records_path, embeddings_path = sample_artifacts
    loader = _install_fake_sentence_transformer(monkeypatch, query_vector=[1.0, 0.0, 0.0])

    service = SimilarTicketRetrieverService(
        records_path=records_path,
        embeddings_path=embeddings_path,
        model_name=DEFAULT_RETRIEVAL_MODEL,
        default_threshold=0.30,
    )
    test_app = _create_authed_app()
    test_app.dependency_overrides[get_similar_ticket_retriever] = lambda: service

    with TestClient(test_app) as client:
        response = client.post(
            "/api/v1/predictions/similar-tickets",
            json={"text": "  Charged twice on my invoice  ", "top_k": 5},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["query"] == "Charged twice on my invoice"
    assert body["model_name"] == DEFAULT_RETRIEVAL_MODEL
    assert body["top_k"] == 5
    assert body["similarity_threshold"] == 0.30
    assert body["total_results"] == 2  # record 10 (score 0.0) filtered by threshold

    results = body["results"]
    assert [r["record_id"] for r in results] == [25, 42]
    assert results[0]["similarity_score"] == 1.0
    assert results[1]["similarity_score"] == 0.8
    assert results[0]["resolution"] == "Issued a refund for the duplicate charge."
    assert results[1]["resolution"] is None
    assert set(results[0].keys()) == {
        "record_id",
        "subject",
        "body",
        "similarity_score",
        "queue",
        "priority",
        "language",
        "resolution",
    }
    assert loader.call_count == 1


def test_top_k_and_similarity_threshold_and_lazy_single_load(
    monkeypatch: pytest.MonkeyPatch,
    sample_artifacts: tuple[Path, Path],
) -> None:
    records_path, embeddings_path = sample_artifacts
    loader = _install_fake_sentence_transformer(monkeypatch, query_vector=[1.0, 0.0, 0.0])

    service = SimilarTicketRetrieverService(
        records_path=records_path,
        embeddings_path=embeddings_path,
    )
    assert service.is_loaded is False

    top_one = service.retrieve("Duplicate charge", top_k=1, similarity_threshold=0.0)
    high_thresh = service.retrieve("Duplicate charge", top_k=5, similarity_threshold=0.9)
    none_pass = service.retrieve("Duplicate charge", top_k=5, similarity_threshold=1.0)

    assert service.is_loaded is True
    assert loader.call_count == 1
    assert [r.record_id for r in top_one.results] == [25]
    assert [r.record_id for r in high_thresh.results] == [25]
    assert [r.record_id for r in none_pass.results] == [25]


def test_threshold_filtering_can_return_empty_results(
    monkeypatch: pytest.MonkeyPatch,
    sample_artifacts: tuple[Path, Path],
) -> None:
    records_path, embeddings_path = sample_artifacts
    # Orthogonal vector has cosine similarity 0.0 with all 3 stored vectors.
    _install_fake_sentence_transformer(monkeypatch, query_vector=[0.0, 0.0, 1.0])
    service = SimilarTicketRetrieverService(
        records_path=records_path,
        embeddings_path=embeddings_path,
    )
    result = service.retrieve("Completely unrelated query", top_k=5, similarity_threshold=0.5)
    assert result.results == []


def test_missing_retrieval_artifacts_returns_503_without_leaking(
    tmp_path: Path,
) -> None:
    missing_records = tmp_path / "missing_records.json"
    missing_embeddings = tmp_path / "missing_embeddings.npy"
    service = SimilarTicketRetrieverService(
        records_path=missing_records,
        embeddings_path=missing_embeddings,
    )

    with pytest.raises(RetrievalArtifactNotFoundError):
        service.retrieve("Billing issue")

    test_app = _create_authed_app()
    test_app.dependency_overrides[get_similar_ticket_retriever] = lambda: service
    with TestClient(test_app) as client:
        response = client.post(
            "/api/v1/predictions/similar-tickets",
            json={"text": "Billing issue"},
        )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Similar ticket retrieval artifacts are unavailable."
    )
    assert str(tmp_path) not in response.text


def test_record_and_embedding_alignment_mismatch_rejected(
    monkeypatch: pytest.MonkeyPatch,
    sample_artifacts: tuple[Path, Path],
    tmp_path: Path,
) -> None:
    records_path, _ = sample_artifacts
    wrong_embeddings_path = tmp_path / "wrong_embeddings.npy"
    np.save(wrong_embeddings_path, np.ones((2, 3), dtype=np.float32))
    _install_fake_sentence_transformer(monkeypatch, query_vector=[1.0, 0.0, 0.0])

    service = SimilarTicketRetrieverService(
        records_path=records_path,
        embeddings_path=wrong_embeddings_path,
    )
    with pytest.raises(RetrievalArtifactLoadError, match="does not match"):
        service.retrieve("Billing issue")

    test_app = _create_authed_app()
    test_app.dependency_overrides[get_similar_ticket_retriever] = lambda: service
    with TestClient(test_app) as client:
        response = client.post(
            "/api/v1/predictions/similar-tickets",
            json={"text": "Billing issue"},
        )
    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Similar ticket retrieval service could not be loaded."
    )


def test_retrieval_encode_failure_returns_500_without_leaking(
    monkeypatch: pytest.MonkeyPatch,
    sample_artifacts: tuple[Path, Path],
) -> None:
    records_path, embeddings_path = sample_artifacts
    _install_fake_sentence_transformer(
        monkeypatch,
        query_vector=[1.0, 0.0, 0.0],
        encode_error=RuntimeError("secret_encoder_crash"),
    )
    service = SimilarTicketRetrieverService(
        records_path=records_path,
        embeddings_path=embeddings_path,
    )
    test_app = _create_authed_app()
    test_app.dependency_overrides[get_similar_ticket_retriever] = lambda: service

    with TestClient(test_app) as client:
        response = client.post(
            "/api/v1/predictions/similar-tickets",
            json={"text": "Billing issue"},
        )
    assert response.status_code == 500
    assert response.json()["detail"] == "Similar ticket retrieval failed."
    assert "secret_encoder_crash" not in response.text


@pytest.mark.parametrize(
    "invalid_payload",
    [
        {},
        {"text": ""},
        {"text": "   \n\t  "},
        {"text": None},
        {"text": "Valid", "top_k": 0},
        {"text": "Valid", "top_k": 21},
        {"text": "Valid", "similarity_threshold": -0.1},
        {"text": "Valid", "similarity_threshold": 1.1},
    ],
)
def test_similar_tickets_api_rejects_invalid_requests(invalid_payload: dict) -> None:
    test_app = _create_authed_app()
    with TestClient(test_app) as client:
        response = client.post(
            "/api/v1/predictions/similar-tickets",
            json=invalid_payload,
        )
    assert response.status_code == 422


def test_all_four_prediction_routes_present_in_openapi_and_docs() -> None:
    test_app = create_app()
    with TestClient(test_app) as client:
        assert client.get("/docs").status_code == 200
        paths = client.get("/openapi.json").json()["paths"]
        assert "post" in paths["/api/v1/predictions/queue"]
        assert "post" in paths["/api/v1/predictions/sentiment"]
        assert "post" in paths["/api/v1/predictions/priority"]
        assert "post" in paths["/api/v1/predictions/similar-tickets"]


def test_invalid_embedding_dimensions_rejected(
    monkeypatch: pytest.MonkeyPatch,
    sample_artifacts: tuple[Path, Path],
    tmp_path: Path,
) -> None:
    records_path, embeddings_path = sample_artifacts
    _install_fake_sentence_transformer(monkeypatch, query_vector=[1.0, 0.0, 0.0])

    # 1D array rejected.
    one_d_path = tmp_path / "one_d.npy"
    np.save(one_d_path, np.ones((3,), dtype=np.float32))
    one_d_service = SimilarTicketRetrieverService(
        records_path=records_path,
        embeddings_path=one_d_path,
    )
    with pytest.raises(RetrievalArtifactLoadError, match="2D array"):
        one_d_service.retrieve("Billing issue")

    # Wrong 2D feature dimension rejected when expected_dim is configured.
    wrong_dim_service = SimilarTicketRetrieverService(
        records_path=records_path,
        embeddings_path=embeddings_path,
        expected_dim=384,
    )
    with pytest.raises(RetrievalArtifactLoadError, match="expected dimension"):
        wrong_dim_service.retrieve("Billing issue")


@pytest.mark.parametrize("bad_value", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_embedding_values_rejected(
    monkeypatch: pytest.MonkeyPatch,
    sample_artifacts: tuple[Path, Path],
    tmp_path: Path,
    bad_value: float,
) -> None:
    records_path, _ = sample_artifacts
    bad_embeddings_path = tmp_path / "non_finite.npy"
    matrix = np.asarray(
        [
            [bad_value, 0.0, 0.0],
            [1.0, 0.0, 0.0],
            [0.8, 0.6, 0.0],
        ],
        dtype=np.float32,
    )
    np.save(bad_embeddings_path, matrix)
    _install_fake_sentence_transformer(monkeypatch, query_vector=[1.0, 0.0, 0.0])

    service = SimilarTicketRetrieverService(
        records_path=records_path,
        embeddings_path=bad_embeddings_path,
    )
    with pytest.raises(RetrievalArtifactLoadError, match="non-finite"):
        service.retrieve("Billing issue")


def test_missing_retrieval_artifact_does_not_affect_other_predictions(
    tmp_path: Path,
) -> None:
    from app.services.ml.queue_classifier import QueuePrediction, get_queue_classifier

    missing_service = SimilarTicketRetrieverService(
        records_path=tmp_path / "missing.json",
        embeddings_path=tmp_path / "missing.npy",
    )
    healthy_queue = MagicMock()
    healthy_queue.predict.return_value = QueuePrediction(
        predicted_queue="Billing and Payments",
        model_name="tfidf_linear_svc_balanced",
        artifact_id="queue_tfidf_linear_svc_balanced.joblib",
        confidence=None,
    )

    test_app = _create_authed_app()
    test_app.dependency_overrides[get_similar_ticket_retriever] = lambda: missing_service
    test_app.dependency_overrides[get_queue_classifier] = lambda: healthy_queue

    with TestClient(test_app) as client:
        similar_res = client.post(
            "/api/v1/predictions/similar-tickets",
            json={"text": "Billing issue"},
        )
        queue_res = client.post(
            "/api/v1/predictions/queue",
            json={"text": "Billing issue"},
        )

    assert similar_res.status_code == 503
    assert queue_res.status_code == 200
    assert queue_res.json()["predicted_queue"] == "Billing and Payments"
