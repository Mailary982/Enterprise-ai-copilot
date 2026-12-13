from dataclasses import dataclass


@dataclass(frozen=True)
class TextChunk:
    text: str
    chunk_index: int
    page_number: int


class TextChunker:

    def __init__(
        self,
        chunk_size: int = 1000,
        overlap: int = 150,
    ) -> None:

        if chunk_size <= 0:
            raise ValueError(
                "chunk_size must be positive."
            )

        if overlap < 0:
            raise ValueError(
                "overlap cannot be negative."
            )

        if overlap >= chunk_size:
            raise ValueError(
                "overlap must be smaller than chunk_size."
            )

        self.chunk_size = chunk_size
        self.overlap = overlap

    def chunk_page(
        self,
        text: str,
        page_number: int,
    ) -> list[TextChunk]:

        text = text.strip()

        if not text:
            return []

        chunks: list[TextChunk] = []

        start = 0
        chunk_index = 0

        while start < len(text):

            end = min(
                start + self.chunk_size,
                len(text),
            )

            chunk_text = text[
                start:end
            ].strip()

            if chunk_text:

                chunks.append(
                    TextChunk(
                        text=chunk_text,
                        chunk_index=chunk_index,
                        page_number=page_number,
                    )
                )

                chunk_index += 1

            if end >= len(text):
                break

            start = end - self.overlap

        return chunks