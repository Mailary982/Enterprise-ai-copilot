import pytest

from app.ingestion.storage.local import (
    LocalObjectStorage,
)


@pytest.mark.asyncio
async def test_save_and_read(
    tmp_path,
) -> None:

    storage = LocalObjectStorage(
        base_path=str(tmp_path)
    )

    uri = await storage.save(
        "tenant/document/test.txt",
        b"hello world",
    )

    assert await storage.exists(
        uri
    )

    data = await storage.read(
        uri
    )

    assert data == b"hello world"


@pytest.mark.asyncio
async def test_delete_removes_object(
    tmp_path,
) -> None:

    storage = LocalObjectStorage(
        base_path=str(tmp_path)
    )

    uri = await storage.save(
        "tenant/document/test.txt",
        b"hello world",
    )

    assert await storage.exists(
        uri
    )

    await storage.delete(
        uri
    )

    assert not await storage.exists(
        uri
    )


@pytest.mark.asyncio
async def test_read_missing_object_raises(
    tmp_path,
) -> None:

    storage = LocalObjectStorage(
        base_path=str(tmp_path)
    )

    missing_uri = str(
        tmp_path / "missing.txt"
    )

    with pytest.raises(
        FileNotFoundError
    ):

        await storage.read(
            missing_uri
        )


@pytest.mark.asyncio
async def test_path_traversal_is_rejected(
    tmp_path,
) -> None:

    storage = LocalObjectStorage(
        base_path=str(tmp_path)
    )

    with pytest.raises(
        ValueError,
        match="escapes",
    ):

        await storage.save(
            "../outside.txt",
            b"secret",
        )


@pytest.mark.asyncio
async def test_delete_missing_object_is_safe(
    tmp_path,
) -> None:

    storage = LocalObjectStorage(
        base_path=str(tmp_path)
    )

    missing_uri = str(
        tmp_path / "missing.txt"
    )

    await storage.delete(
        missing_uri
    )

    assert not await storage.exists(
        missing_uri
    )