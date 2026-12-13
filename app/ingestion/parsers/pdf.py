import io

import fitz

from app.ingestion.parsers.base import (
    DocumentParser,
    ParsedPage,
)


class PDFParser(DocumentParser):

    async def parse(
        self,
        data: bytes,
    ) -> list[ParsedPage]:

        try:
            document = fitz.open(
                stream=io.BytesIO(data),
                filetype="pdf",
            )
        except Exception as exc:
            raise ValueError(
                "Unable to parse PDF document."
            ) from exc

        pages: list[ParsedPage] = []

        try:

            for page_index in range(
                document.page_count
            ):

                page = document.load_page(
                    page_index
                )

                text = page.get_text(
                    "text"
                )

                pages.append(
                    ParsedPage(
                        page_number=page_index + 1,
                        text=text,
                    )
                )

        finally:
            document.close()

        return pages