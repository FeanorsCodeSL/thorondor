from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable


@dataclass
class ChunkResult:
    text: str
    start_index: int
    end_index: int
    token_count: int = 0
    segment_indices: list[int] = field(default_factory=list)
    chunk_strategy: str = "cluster-semantic-dp"
    embedding_degraded: bool = False
    verbatim: bool = False

    def __len__(self) -> int:
        return len(self.text)

    def __repr__(self) -> str:
        preview = self.text[:50] + "..." if len(self.text) > 50 else self.text
        return (
            f"ChunkResult(text='{preview}', "
            f"start={self.start_index}, end={self.end_index}, "
            f"tokens={self.token_count})"
        )


@runtime_checkable
class AsyncEmbedder(Protocol):
    async def embed(self, texts: list[str]) -> list[list[float]]: ...
