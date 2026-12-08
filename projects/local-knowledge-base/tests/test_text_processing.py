import pytest

from text_processing import MAX_FILE_SIZE_BYTES, SUPPORTED_EXTENSIONS, normalize_query, split_into_chunks


def test_supported_extensions_and_file_size_limit():
    assert ".txt" in SUPPORTED_EXTENSIONS
    assert ".py" in SUPPORTED_EXTENSIONS
    assert MAX_FILE_SIZE_BYTES == 5 * 1024 * 1024


def test_chunks_have_one_based_inclusive_line_ranges_without_final_newline():
    chunks = split_into_chunks("alpha\nbeta\ngamma", chunk_lines=2, overlap_lines=0)
    assert [(chunk["start_line"], chunk["end_line"]) for chunk in chunks] == [(1, 2), (3, 3)]
    assert [chunk["text"] for chunk in chunks] == ["alpha\nbeta", "gamma"]


def test_chunks_overlap_by_requested_lines():
    chunks = split_into_chunks("1\n2\n3\n4\n5", chunk_lines=3, overlap_lines=1)
    assert [chunk["text"] for chunk in chunks] == ["1\n2\n3", "3\n4\n5"]
    assert [(c["start_line"], c["end_line"]) for c in chunks] == [(1, 3), (3, 5)]


def test_blank_and_whitespace_only_queries_normalize_to_empty():
    assert normalize_query("  \n\t ") == ""
    assert normalize_query("  Local   Search\n") == "Local Search"


def test_invalid_chunk_parameters_are_rejected():
    with pytest.raises(ValueError):
        split_into_chunks("text", chunk_lines=0)
    with pytest.raises(ValueError):
        split_into_chunks("text", chunk_lines=2, overlap_lines=2)
