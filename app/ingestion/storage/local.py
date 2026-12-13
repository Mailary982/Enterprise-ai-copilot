from pathlib import Path

from app.ingestion.storage.base import ObjectStorage


class LocalObjectStorage(
    ObjectStorage
):

    def __init__(
        self,
        base_path: str = "data/uploads",
    ) -> None:

        self.base_path = (
            Path(base_path)
            .resolve()
        )

        self.base_path.mkdir(
            parents=True,
            exist_ok=True,
        )

    def _resolve_path(
        self,
        uri: str,
    ) -> Path:

        path = Path(uri).resolve()

        try:

            path.relative_to(
                self.base_path
            )

        except ValueError as exc:

            raise ValueError(
                "Storage path escapes the "
                "configured storage directory."
            ) from exc

        return path

    async def save(
        self,
        key: str,
        data: bytes,
    ) -> str:

        path = self._resolve_path(
            str(
                self.base_path / key
            )
        )

        path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        path.write_bytes(data)

        return str(path)

    async def read(
        self,
        uri: str,
    ) -> bytes:

        path = self._resolve_path(
            uri
        )

        if not path.exists():

            raise FileNotFoundError(
                f"Stored object not found: {uri}"
            )

        if not path.is_file():

            raise ValueError(
                "Stored object is not a file."
            )

        return path.read_bytes()

    async def delete(
        self,
        uri: str,
    ) -> None:

        path = self._resolve_path(
            uri
        )

        if path.exists():

            if not path.is_file():

                raise ValueError(
                    "Stored object is not a file."
                )

            path.unlink()

    async def exists(
        self,
        uri: str,
    ) -> bool:

        path = self._resolve_path(
            uri
        )

        return (
            path.exists()
            and path.is_file()
        )