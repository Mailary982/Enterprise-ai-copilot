from __future__ import annotations

import argparse
import asyncio
import json
import uuid
from pathlib import Path

from sqlalchemy import select

from app.db.session import AsyncSessionLocal
from app.models.document import Document, DocumentStatus
from app.models.document_chunk import DocumentChunk


async def export_chunk_catalog(
    output_path: Path,
    tenant_id: uuid.UUID,
) -> int:
    """
    Export indexed document chunks for evaluation dataset authoring.

    The catalog contains the real chunk UUIDs from PostgreSQL so
    evaluation cases can reference stable production chunk IDs.
    """

    async with AsyncSessionLocal() as session:
        statement = (
            select(
                DocumentChunk.id,
                DocumentChunk.document_id,
                DocumentChunk.chunk_index,
                DocumentChunk.content,
                DocumentChunk.chunk_metadata,
                Document.name,
            )
            .join(
                Document,
                Document.id == DocumentChunk.document_id,
            )
            .where(
                DocumentChunk.tenant_id == tenant_id,
                Document.tenant_id == tenant_id,
                Document.status == DocumentStatus.INDEXED,
            )
            .order_by(
                Document.name.asc(),
                DocumentChunk.chunk_index.asc(),
            )
        )

        result = await session.execute(statement)
        rows = result.all()

    catalog: list[dict[str, object]] = []

    for row in rows:
        metadata = row.chunk_metadata or {}

        catalog.append(
            {
                "chunk_id": str(row.id),
                "document_id": str(row.document_id),
                "document_name": row.name,
                "chunk_index": row.chunk_index,
                "page_number": metadata.get("page_number"),
                "content": row.content,
            }
        )

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path.write_text(
        json.dumps(
            catalog,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    return len(catalog)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Export indexed document chunks for "
            "RAG evaluation dataset authoring."
        )
    )

    parser.add_argument(
        "--tenant-id",
        required=True,
        help="Tenant UUID whose indexed chunks should be exported.",
    )

    parser.add_argument(
        "--output",
        default="tests/evaluation/datasets/chunks.json",
        help="Output JSON path.",
    )

    args = parser.parse_args()

    tenant_id = uuid.UUID(args.tenant_id)

    count = asyncio.run(
        export_chunk_catalog(
            output_path=Path(args.output),
            tenant_id=tenant_id,
        )
    )

    print(
        f"Exported {count} indexed chunks to "
        f"{args.output}"
    )


if __name__ == "__main__":
    main()