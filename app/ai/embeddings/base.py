from abc import ABC, abstractmethod


class EmbeddingProvider(ABC):
    @abstractmethod
    async def embed(
        self,
        text: str,
    ) -> list[float]:
        """Generate an embedding vector."""
