"""
多知识库（用户选库）的测试。

- 知识库只能用服务端白名单里的 id 选，客户端不能传路径。
- 只读知识库（公开评测语料）拒绝上传。
- 选的 kb 一路传到检索层。
- 不触碰任何真实 Chroma 目录：路径解析是纯函数，API 层的检索与入库全部 mock。
"""

import io
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

import store


@pytest.fixture
def client():
    from api import app

    return TestClient(app)


class TestResolve:
    def test_default_kb_follows_db_dir(self, monkeypatch, tmp_path):
        monkeypatch.setattr(store, "DB_DIR", tmp_path)
        assert store.kb_path("default") == tmp_path

    def test_public_kb_has_its_own_directory(self):
        assert store.kb_path("wiki-automation").name == "chroma_data_public"
        assert store.kb_path("wiki-automation") != store.kb_path("default")

    def test_unknown_kb_is_rejected(self):
        with pytest.raises(store.UnknownKnowledgeBase):
            store.kb_path("../../etc")

    def test_public_kb_is_read_only(self):
        store.ensure_writable("default")
        with pytest.raises(store.ReadOnlyKnowledgeBase):
            store.ensure_writable("wiki-automation")

    def test_listing_does_not_expose_paths(self):
        with patch("store.stats", return_value={"chunks": 7, "sources": []}):
            listed = store.list_knowledge_bases()
        assert {kb["id"] for kb in listed} == set(store.KNOWLEDGE_BASES)
        for kb in listed:
            assert set(kb) == {"id", "name", "description", "chunks", "read_only"}


class TestApi:
    def test_list_endpoint(self, client):
        with patch("api.list_knowledge_bases", return_value=[
            {"id": "default", "name": "我的文档", "description": "", "chunks": 3, "read_only": False},
        ]):
            resp = client.get("/knowledge-bases")
        assert resp.status_code == 200
        assert resp.json()[0]["id"] == "default"

    def test_query_passes_kb_to_ask(self, client):
        with patch("api.ask", return_value={"answer": "ok", "sources": []}) as mock_ask:
            resp = client.post("/query", json={"question": "What is Modbus?", "kb": "wiki-automation"})
        assert resp.status_code == 200
        mock_ask.assert_called_once_with("What is Modbus?", kb="wiki-automation")

    def test_query_without_kb_uses_default(self, client):
        with patch("api.ask", return_value={"answer": "ok", "sources": []}) as mock_ask:
            client.post("/query", json={"question": "实习期是多久？"})
        mock_ask.assert_called_once_with("实习期是多久？", kb="default")

    def test_query_with_unknown_kb_is_422(self, client):
        with patch("api.ask") as mock_ask:
            resp = client.post("/query", json={"question": "q", "kb": "C:/Windows"})
        assert resp.status_code == 422
        mock_ask.assert_not_called()

    def test_search_passes_kb(self, client):
        with patch("api.vector_search", return_value=[]) as mock_search:
            client.post("/search", json={"query": "Modbus", "kb": "wiki-automation"})
        mock_search.assert_called_once_with("Modbus", top_k=5, kb="wiki-automation")

    def test_upload_to_read_only_kb_is_403(self, client):
        with patch("api.add_chunks") as mock_add, patch("api.delete_source") as mock_del:
            resp = client.post(
                "/documents/upload",
                files={"file": ("x.txt", io.BytesIO(b"data " * 20), "text/plain")},
                data={"kb": "wiki-automation"},
            )
        assert resp.status_code == 403
        mock_add.assert_not_called()
        mock_del.assert_not_called()

    def test_upload_to_unknown_kb_is_422(self, client):
        with patch("api.add_chunks") as mock_add:
            resp = client.post(
                "/documents/upload",
                files={"file": ("x.txt", io.BytesIO(b"data " * 20), "text/plain")},
                data={"kb": "nope"},
            )
        assert resp.status_code == 422
        mock_add.assert_not_called()


class TestAsk:
    def test_ask_retrieves_from_the_selected_kb(self):
        import ask

        hit = {"source": "Modbus.md", "page": 1, "text": "Modbus was published by Modicon.", "distance": 0.3}
        with (
            patch("ask.stats", return_value={"chunks": 900, "sources": ["Modbus.md"]}) as mock_stats,
            patch("ask.search", return_value=[hit]) as mock_search,
            patch("ask._call_llm", return_value="Modicon [Modbus.md p.1]"),
        ):
            ask.ask("Who published Modbus?", kb="wiki-automation")
        mock_stats.assert_called_once_with("wiki-automation")
        assert mock_search.call_args.kwargs["kb"] == "wiki-automation"
