from abc import ABC, abstractmethod


class ObjectStorage(ABC):

    @abstractmethod
    async def save(
        self,
        key: str,
        data: bytes,
    ) -> str:
        """Store an object and return its storage URI."""

    @abstractmethod
    async def read(
        self,
        uri: str,
    ) -> bytes:
        """Read an object from storage."""

    @abstractmethod
    async def delete(
        self,
        uri: str,
    ) -> None:
        """Delete an object."""

    @abstractmethod
    async def exists(
        self,
        uri: str,
    ) -> bool:
        """Check whether an object exists."""