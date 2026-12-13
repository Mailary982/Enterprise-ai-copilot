from app.rag.schemas import RetrievedEvidence


class ContextBuilder:

    @staticmethod
    def build(
        evidence: list[RetrievedEvidence],
    ) -> str:

        if not evidence:
            return ""

        sections: list[str] = []

        for index, item in enumerate(
            evidence,
            start=1,
        ):
            page = (
                str(item.page_number)
                if item.page_number is not None
                else "Unknown"
            )

            sections.append(
                "\n".join(
                    [
                        f"[Evidence {index}]",
                        f"Document: {item.document_name}",
                        f"Page: {page}",
                        f"Chunk: {item.chunk_index}",
                        f"Relevance: {item.rrf_score:.3f}",
                        "",
                        item.content.strip(),
                    ]
                )
            )

        return "\n\n".join(sections)