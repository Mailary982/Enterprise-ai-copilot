import pytest

from app.ingestion.chunking.text_chunker import (
    TextChunk,
    TextChunker,
)


def test_chunker_rejects_non_positive_chunk_size():

    with pytest.raises(
        ValueError,
        match="chunk_size must be positive",
    ):

        TextChunker(
            chunk_size=0,
            overlap=0,
        )


def test_chunker_rejects_negative_overlap():

    with pytest.raises(
        ValueError,
        match="overlap cannot be negative",
    ):

        TextChunker(
            chunk_size=100,
            overlap=-1,
        )


def test_chunker_rejects_overlap_equal_to_chunk_size():

    with pytest.raises(
        ValueError,
        match="overlap must be smaller than chunk_size",
    ):

        TextChunker(
            chunk_size=100,
            overlap=100,
        )


def test_chunker_rejects_overlap_greater_than_chunk_size():

    with pytest.raises(
        ValueError,
        match="overlap must be smaller than chunk_size",
    ):

        TextChunker(
            chunk_size=100,
            overlap=150,
        )


def test_empty_text_returns_no_chunks():

    chunker = TextChunker(
        chunk_size=100,
        overlap=20,
    )

    assert (
        chunker.chunk_page(
            text="",
            page_number=1,
        )
        == []
    )


def test_whitespace_only_text_returns_no_chunks():

    chunker = TextChunker(
        chunk_size=100,
        overlap=20,
    )

    assert (
        chunker.chunk_page(
            text="   \n\n\t  ",
            page_number=1,
        )
        == []
    )


def test_short_text_creates_single_chunk():

    chunker = TextChunker(
        chunk_size=100,
        overlap=20,
    )

    chunks = chunker.chunk_page(
        text="Hello world",
        page_number=3,
    )

    assert len(chunks) == 1

    assert isinstance(
        chunks[0],
        TextChunk,
    )

    assert chunks[0].text == "Hello world"
    assert chunks[0].chunk_index == 0
    assert chunks[0].page_number == 3


def test_text_is_stripped():

    chunker = TextChunker(
        chunk_size=100,
        overlap=20,
    )

    chunks = chunker.chunk_page(
        text="   Hello world   ",
        page_number=1,
    )

    assert len(chunks) == 1
    assert chunks[0].text == "Hello world"


def test_text_is_split_at_chunk_size():

    chunker = TextChunker(
        chunk_size=10,
        overlap=0,
    )

    chunks = chunker.chunk_page(
        text="abcdefghijABCDEFGHIJ",
        page_number=1,
    )

    assert len(chunks) == 2

    assert chunks[0].text == "abcdefghij"
    assert chunks[1].text == "ABCDEFGHIJ"


def test_chunk_indexes_are_sequential():

    chunker = TextChunker(
        chunk_size=10,
        overlap=0,
    )

    chunks = chunker.chunk_page(
        text="abcdefghijABCDEFGHIJ1234567890",
        page_number=1,
    )

    assert [
        chunk.chunk_index
        for chunk in chunks
    ] == [0, 1, 2]


def test_page_number_is_preserved():

    chunker = TextChunker(
        chunk_size=10,
        overlap=0,
    )

    chunks = chunker.chunk_page(
        text="abcdefghijABCDEFGHIJ",
        page_number=7,
    )

    assert all(
        chunk.page_number == 7
        for chunk in chunks
    )


def test_chunk_overlap_is_applied():

    chunker = TextChunker(
        chunk_size=10,
        overlap=3,
    )

    chunks = chunker.chunk_page(
        text="0123456789abcdefghij",
        page_number=1,
    )

    assert len(chunks) == 3

    assert chunks[0].text == "0123456789"
    assert chunks[1].text == "789abcdefg"
    assert chunks[2].text == "efghij"


def test_last_chunk_can_be_smaller_than_chunk_size():

    chunker = TextChunker(
        chunk_size=10,
        overlap=0,
    )

    chunks = chunker.chunk_page(
        text="123456789012345",
        page_number=1,
    )

    assert len(chunks) == 2

    assert chunks[0].text == "1234567890"
    assert chunks[1].text == "12345"


def test_chunking_long_text_preserves_all_content_without_overlap():

    text = "a" * 250

    chunker = TextChunker(
        chunk_size=100,
        overlap=0,
    )

    chunks = chunker.chunk_page(
        text=text,
        page_number=1,
    )

    assert len(chunks) == 3

    reconstructed = "".join(
        chunk.text
        for chunk in chunks
    )

    assert reconstructed == text


def test_chunking_is_deterministic():

    text = (
        "This is a deterministic "
        "chunking test."
    )

    chunker = TextChunker(
        chunk_size=10,
        overlap=2,
    )

    first = chunker.chunk_page(
        text=text,
        page_number=1,
    )

    second = chunker.chunk_page(
        text=text,
        page_number=1,
    )

    assert first == second