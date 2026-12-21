
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch

import app as module


@pytest.fixture
def client():
    module.app.state.startup_error = None

    with patch.object(module, "ensure_index"):
        with TestClient(module.app) as test_client:
            yield test_client


def test_health(client):
    with patch.object(module.client, "ping", return_value=True):
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["opensearch"] is True


def test_chat_rejects_short_question(client):
    response = client.post(
        "/chat",
        json={"question": "Hi"}
    )

    assert response.status_code == 422


def test_chat_success(client):
    fake_results = {
        "hits": {
            "hits": [
                {
                    "_score": 0.95,
                    "_source": {
                        "title": "Refund Policy",
                        "text": "Refund requests must be reviewed by the support lead.",
                        "source": "support-policy"
                    }
                }
            ]
        }
    }

    with patch.object(module, "embed_text", return_value=[0.1] * 768):
        with patch.object(module.client, "search", return_value=fake_results):
            with patch.object(
                module,
                "generate_answer",
                return_value="Refund requests must be reviewed by the support lead."
            ):
                response = client.post(
                    "/chat",
                    json={"question": "How are refund requests handled?"}
                )

    assert response.status_code == 200
    assert "support lead" in response.json()["answer"]
    assert len(response.json()["sources"]) == 1
    assert response.json()["sources"][0]["title"] == "Refund Policy"


def test_chat_when_no_documents_found(client):
    fake_results = {
        "hits": {
            "hits": []
        }
    }

    with patch.object(module, "embed_text", return_value=[0.1] * 768):
        with patch.object(module.client, "search", return_value=fake_results):
            response = client.post(
                "/chat",
                json={"question": "What is the refund policy?"}
            )

    assert response.status_code == 200
    assert response.json()["sources"] == []
    assert "could not find" in response.json()["answer"].lower()


def test_chat_handles_embedding_failure(client):
    with patch.object(
        module,
        "embed_text",
        side_effect=RuntimeError("Embedding service unavailable")
    ):
        response = client.post(
            "/chat",
            json={"question": "Explain the refund policy"}
        )

    assert response.status_code == 503
    assert "Embedding service unavailable" in response.json()["detail"]


def test_ingest_success(client):
    documents = [
        {
            "id": "test-1",
            "title": "Test Document",
            "text": "This is test content.",
            "source": "test"
        }
    ]

    with patch.object(module, "index_documents", return_value=1):
        response = client.post(
            "/ingest",
            json={"documents": documents}
        )

    assert response.status_code == 200
    assert response.json()["indexed"] == 1
