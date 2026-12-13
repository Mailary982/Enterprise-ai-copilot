from app.ingestion.parsers.base import (
    DocumentParser,
    ParsedPage,
)


class TextParser(DocumentParser):

    async def parse(
        self,
        data: bytes,
    ) -> list[ParsedPage]:

        text = data.decode(
            "utf-8"
        )

        return [
            ParsedPage(
                page_number=1,
                text=text,
            )
        ]