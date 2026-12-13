from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class ParsedPage:
    page_number: int
    text: str


class DocumentParser(ABC):
    @abstractmethod
    async def parse(
        self,
        data: bytes,
    ) -> list[ParsedPage]:
        """Parse document into pages."""
