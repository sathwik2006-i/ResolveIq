"""Unit tests for RAG retrieval filtering and response generation."""

from types import SimpleNamespace

from langchain_core.documents import Document

from app.services import rag_service


class FakeVectorStore:
    def __init__(self, matches):
        self.matches = matches
        self.requested_k = None
        self.requested_question = None

    def similarity_search_with_score(self, question, k):
        self.requested_question = question
        self.requested_k = k
        return self.matches


class FakeChatModel:
    def __init__(self, content="Grounded test answer."):
        self.content = content
        self.prompts = []

    def invoke(self, prompt):
        self.prompts.append(prompt)
        return SimpleNamespace(content=self.content)


def make_document(text, source="test_runbook.md", chunk_id=1):
    return Document(
        page_content=text,
        metadata={
            "source": source,
            "page": None,
            "chunk_id": chunk_id,
        },
    )


def test_rag_keeps_only_chunks_below_distance_threshold(monkeypatch):
    store = FakeVectorStore([
        (make_document("VPN authentication steps."), 0.12),
        (make_document("Unrelated database information.", "db.md", 2), 0.61),
    ])
    model = FakeChatModel()

    monkeypatch.setattr(rag_service, "get_vector_store", lambda: store)
    monkeypatch.setattr(rag_service, "get_chat_model", lambda: model)
    monkeypatch.setattr(rag_service, "MAX_RETRIEVAL_DISTANCE", 0.30)

    answer, sources, used_context = (
        rag_service.answer_from_knowledge_base(
            "Why does VPN authentication fail?",
            top_k=4,
        )
    )

    assert answer == "Grounded test answer."
    assert used_context is True
    assert len(sources) == 1
    assert sources[0].source == "test_runbook.md"
    assert "VPN authentication steps" in model.prompts[0]
    assert "Unrelated database information" not in model.prompts[0]


def test_rag_skips_llm_when_no_chunk_passes_threshold(monkeypatch):
    store = FakeVectorStore([
        (make_document("Unrelated HR policy."), 0.75),
    ])
    model = FakeChatModel()

    monkeypatch.setattr(rag_service, "get_vector_store", lambda: store)
    monkeypatch.setattr(rag_service, "get_chat_model", lambda: model)
    monkeypatch.setattr(rag_service, "MAX_RETRIEVAL_DISTANCE", 0.30)

    answer, sources, used_context = (
        rag_service.answer_from_knowledge_base(
            "What is the salary policy?",
            top_k=4,
        )
    )

    assert "sufficiently relevant" in answer
    assert sources == []
    assert used_context is False
    assert model.prompts == []


def test_rag_rejects_empty_question_without_retrieval(monkeypatch):
    def should_not_be_called():
        raise AssertionError("Vector store should not be accessed")

    monkeypatch.setattr(
        rag_service,
        "get_vector_store",
        should_not_be_called,
    )

    answer, sources, used_context = (
        rag_service.answer_from_knowledge_base("   ")
    )

    assert "valid incident question" in answer
    assert sources == []
    assert used_context is False


def test_rag_rejects_boolean_top_k():
    answer, sources, used_context = (
        rag_service.answer_from_knowledge_base(
            "VPN issue",
            top_k=True,
        )
    )

    assert "valid integer" in answer
    assert sources == []
    assert used_context is False


def test_rag_handles_llm_failure(monkeypatch):
    store = FakeVectorStore([
        (make_document("VPN troubleshooting evidence."), 0.1),
    ])

    class BrokenModel:
        def invoke(self, prompt):
            raise RuntimeError("Ollama unavailable")

    monkeypatch.setattr(rag_service, "get_vector_store", lambda: store)
    monkeypatch.setattr(rag_service, "get_chat_model", lambda: BrokenModel())
    monkeypatch.setattr(rag_service, "MAX_RETRIEVAL_DISTANCE", 0.30)

    answer, sources, used_context = (
        rag_service.answer_from_knowledge_base("VPN authentication issue")
    )

    assert "could not generate a reliable response" in answer
    assert len(sources) == 1
    assert used_context is False
