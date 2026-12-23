from collections.abc import Callable
from dataclasses import dataclass

from ..text_tokens import count_tokens, count_whitespace_tokens
from .recursive_splitter import DEFAULT_SEPARATORS, LEGACY_SEPARATORS

DEFAULT_STRATEGY_VERSION = "cluster-semantic@2"


@dataclass(frozen=True)
class StrategyParams:
    max_chunk_tokens: int
    min_chunk_tokens: int
    initial_segment_tokens: int
    separators: tuple[str, ...] = DEFAULT_SEPARATORS
    length_function: Callable[[str], int] = count_tokens


_STRATEGIES: dict[str, StrategyParams] = {
    DEFAULT_STRATEGY_VERSION: StrategyParams(
        max_chunk_tokens=400,
        min_chunk_tokens=50,
        initial_segment_tokens=50,
        separators=DEFAULT_SEPARATORS,
        length_function=count_tokens,
    ),
}

LEGACY_CLUSTER_SEMANTIC_V1 = StrategyParams(
    max_chunk_tokens=400,
    min_chunk_tokens=50,
    initial_segment_tokens=50,
    separators=LEGACY_SEPARATORS,
    length_function=count_whitespace_tokens,
)


def registered_strategies() -> frozenset[str]:
    return frozenset(_STRATEGIES)


def resolve_strategy(
    version: str,
    overrides: dict[str, int] | None = None,
) -> StrategyParams:
    base = _STRATEGIES.get(version)
    if base is None:
        raise KeyError(f"Unknown strategy_version: {version!r}")
    if not overrides:
        params = base
    else:
        params = StrategyParams(
            max_chunk_tokens=overrides.get("max_chunk_tokens", base.max_chunk_tokens),
            min_chunk_tokens=overrides.get("min_chunk_tokens", base.min_chunk_tokens),
            initial_segment_tokens=overrides.get(
                "initial_segment_tokens", base.initial_segment_tokens
            ),
            separators=base.separators,
            length_function=base.length_function,
        )
    if params.initial_segment_tokens > params.max_chunk_tokens:
        raise ValueError("initial_segment_tokens must be <= max_chunk_tokens")
    if params.min_chunk_tokens > params.max_chunk_tokens:
        raise ValueError("min_chunk_tokens must be <= max_chunk_tokens")
    return params
