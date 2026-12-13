from fastapi import Request
from fastapi.responses import JSONResponse


class AppError(Exception):
    """
    Base application exception.
    """

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        code: str = "application_error",
    ) -> None:
        self.message = message
        self.status_code = status_code
        self.code = code

        super().__init__(message)


class ResourceNotFoundError(AppError):
    """
    Raised when a requested resource does not exist.
    """

    def __init__(
        self,
        message: str = "Resource not found.",
    ) -> None:
        super().__init__(
            message=message,
            status_code=404,
            code="resource_not_found",
        )


class AuthenticationError(AppError):
    """
    Raised when authentication fails.
    """

    def __init__(
        self,
        message: str = "Authentication failed.",
    ) -> None:
        super().__init__(
            message=message,
            status_code=401,
            code="authentication_error",
        )


class AuthorizationError(AppError):
    """
    Raised when the authenticated user
    does not have permission.
    """

    def __init__(
        self,
        message: str = "Not authorized.",
    ) -> None:
        super().__init__(
            message=message,
            status_code=403,
            code="authorization_error",
        )


async def app_error_handler(
    request: Request,
    exc: AppError,
) -> JSONResponse:

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.code,
                "message": exc.message,
            }
        },
    )


async def unexpected_error_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:

    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "internal_server_error",
                "message": (
                    "An unexpected error occurred."
                ),
            }
        },
    )