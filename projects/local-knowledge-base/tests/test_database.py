from database import KnowledgeStore


def test_documents_persist_and_same_filename_reimport_updates(tmp_path):
    path = tmp_path / "knowledge.sqlite3"
    store = KnowledgeStore(path)
    store.initialize()
    first = store.upsert_document("guide.txt", "First version has a green comet.", 33)
    second = store.upsert_document("guide.txt", "Updated version has a blue comet.", 35)
    reopened = KnowledgeStore(path)
    reopened.initialize()

    documents = reopened.list_documents()
    assert len(documents) == 1
    assert documents[0]["id"] == first["id"] == second["id"]
    assert documents[0]["chunk_count"] == 1
    assert reopened.search("blue comet")[0]["filename"] == "guide.txt"
    assert reopened.search("green comet") == []


def test_search_ranks_matching_source_and_empty_or_unknown_queries_are_safe(tmp_path):
    store = KnowledgeStore(tmp_path / "knowledge.sqlite3")
    store.initialize()
    store.upsert_document("alpha.txt", "A short note about local indexing.\nFTS search ranks exact local indexing.", 73)
    store.upsert_document("beta.txt", "A separate note about gardens and flowers.", 45)

    results = store.search("local indexing")
    assert results
    assert results[0]["filename"] == "alpha.txt"
    assert results[0]["start_line"] == 1
    assert results[0]["end_line"] >= 1
    assert results[0]["text"]
    assert store.search("   ") == []
    assert store.search("unmatchedterm") == []


def test_delete_removes_document_and_searchable_chunks(tmp_path):
    store = KnowledgeStore(tmp_path / "knowledge.sqlite3")
    store.initialize()
    document = store.upsert_document("remove.txt", "Distinctive searchable phrase.", 31)

    assert store.delete_document(document["id"]) is True
    assert store.delete_document(document["id"]) is False
    assert store.list_documents() == []
    assert store.search("Distinctive") == []
