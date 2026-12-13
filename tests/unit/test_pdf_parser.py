import fitz
import pytest

from app.ingestion.parsers.pdf import PDFParser


def create_pdf(
    pages: list[str],
) -> bytes:

    document = fitz.open()

    for text in pages:

        page = document.new_page()

        page.insert_text(
            (72, 72),
            text,
        )

    data = document.tobytes()

    document.close()

    return data


@pytest.mark.asyncio
async def test_pdf_parser_extracts_single_page():

    data = create_pdf(
        ["Hello PDF world"]
    )

    parser = PDFParser()

    pages = await parser.parse(
        data
    )

    assert len(pages) == 1

    assert pages[0].page_number == 1

    assert (
        "Hello PDF world"
        in pages[0].text
    )


@pytest.mark.asyncio
async def test_pdf_parser_extracts_multiple_pages():

    data = create_pdf(
        [
            "Page one content",
            "Page two content",
            "Page three content",
        ]
    )

    parser = PDFParser()

    pages = await parser.parse(
        data
    )

    assert len(pages) == 3

    assert [
        page.page_number
        for page in pages
    ] == [1, 2, 3]

    assert (
        "Page one content"
        in pages[0].text
    )

    assert (
        "Page two content"
        in pages[1].text
    )

    assert (
        "Page three content"
        in pages[2].text
    )


@pytest.mark.asyncio
async def test_pdf_parser_preserves_page_order():

    data = create_pdf(
        [
            "FIRST PAGE",
            "SECOND PAGE",
            "THIRD PAGE",
        ]
    )

    parser = PDFParser()

    pages = await parser.parse(
        data
    )

    assert (
        pages[0].text.strip()
        == "FIRST PAGE"
    )

    assert (
        pages[1].text.strip()
        == "SECOND PAGE"
    )

    assert (
        pages[2].text.strip()
        == "THIRD PAGE"
    )


@pytest.mark.asyncio
async def test_pdf_parser_returns_empty_text_for_empty_page():

    document = fitz.open()

    document.new_page()

    data = document.tobytes()

    document.close()

    parser = PDFParser()

    pages = await parser.parse(
        data
    )

    assert len(pages) == 1

    assert pages[0].page_number == 1

    assert pages[0].text == ""


@pytest.mark.asyncio
async def test_pdf_parser_rejects_invalid_pdf():

    parser = PDFParser()

    with pytest.raises(
        ValueError,
        match="Unable to parse PDF document",
    ):

        await parser.parse(
            b"this is not a pdf"
        )


@pytest.mark.asyncio
async def test_pdf_parser_returns_parsed_page_objects():

    data = create_pdf(
        ["Test content"]
    )

    parser = PDFParser()

    pages = await parser.parse(
        data
    )

    assert hasattr(
        pages[0],
        "page_number",
    )

    assert hasattr(
        pages[0],
        "text",
    )