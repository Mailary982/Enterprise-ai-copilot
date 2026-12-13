import hashlib
import re
from pathlib import Path

from fastapi import UploadFile

from app.config.settings import get_settings


class DocumentValidationError(
    Exception
):
    pass


class DocumentAlreadyExistsError(
    Exception
):
    pass


class DocumentService:

    ALLOWED_CONTENT_TYPES = {
        "application/pdf",
        "text/plain",
    }

    ALLOWED_EXTENSIONS = {
        ".pdf",
        ".txt",
    }

    MAX_FILENAME_LENGTH = 255

    @staticmethod
    def sanitize_filename(
        filename: str,
    ) -> str:

        filename = Path(
            filename
        ).name

        filename = re.sub(
            r"[^A-Za-z0-9._-]",
            "_",
            filename,
        )

        filename = filename.strip(
            " ."
        )

        if len(filename) > (
            DocumentService.MAX_FILENAME_LENGTH
        ):

            filename = filename[
                :DocumentService.MAX_FILENAME_LENGTH
            ]

        return (
            filename
            or "document"
        )

    @classmethod
    async def validate_upload(
        cls,
        file: UploadFile,
    ) -> tuple[
        bytes,
        str,
        str,
    ]:

        settings = get_settings()

        if not file.filename:

            raise DocumentValidationError(
                "Filename is required."
            )

        filename = cls.sanitize_filename(
            file.filename
        )

        if not filename:

            raise DocumentValidationError(
                "Filename is invalid."
            )

        extension = Path(
            filename
        ).suffix.lower()

        if extension not in (
            cls.ALLOWED_EXTENSIONS
        ):

            raise DocumentValidationError(
                f"Unsupported file extension: "
                f"{extension}"
            )

        if file.content_type not in (
            cls.ALLOWED_CONTENT_TYPES
        ):

            raise DocumentValidationError(
                f"Unsupported content type: "
                f"{file.content_type}"
            )

        data = await file.read()

        max_size = (
            settings.max_document_size_mb
            * 1024
            * 1024
        )

        if len(data) > max_size:

            raise DocumentValidationError(
                "File exceeds maximum allowed size."
            )

        if not data:

            raise DocumentValidationError(
                "Uploaded file is empty."
            )

        if extension == ".pdf":

            if not data.startswith(
                b"%PDF"
            ):

                raise DocumentValidationError(
                    "Uploaded file is not a valid PDF."
                )

        elif extension == ".txt":

            try:

                data.decode(
                    "utf-8"
                )

            except UnicodeDecodeError as exc:

                raise DocumentValidationError(
                    "Text file must be valid UTF-8."
                ) from exc

        checksum = hashlib.sha256(
            data
        ).hexdigest()

        return (
            data,
            checksum,
            filename,
        )