import asyncio
from collections.abc import Awaitable, Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
import gc
import logging
import time
from typing import Any

import numpy as np

from ..text_tokens import count_tokens
from .base import AsyncEmbedder, ChunkResult
from .recursive_splitter import DEFAULT_SEPARATORS, RecursiveCharacterTextSplitter

logger = logging.getLogger(__name__)


class ClusterSemanticChunker:
    def __init__(
        self,
        embedder: AsyncEmbedder | Callable[[list[str]], Awaitable[list[list[float]]]],
        max_chunk_size: int = 400,
        min_chunk_size: int = 50,
        initial_segment_size: int = 50,
        length_function: Callable[[str], int] | None = None,
        separators: Sequence[str] | None = None,
        max_segments_dp: int = 10_000,
        reward_cache_max_size: int = 100_000,
        dp_executor: ThreadPoolExecutor | None = None,
    ) -> None:
        if isinstance(max_chunk_size, bool) or max_chunk_size < 1:
            raise ValueError("max_chunk_size must be >= 1")
        if isinstance(min_chunk_size, bool) or min_chunk_size < 1:
            raise ValueError("min_chunk_size must be >= 1")
        if isinstance(initial_segment_size, bool) or initial_segment_size < 1:
            raise ValueError("initial_segment_size must be >= 1")
        if isinstance(max_segments_dp, bool) or max_segments_dp < 1:
            raise ValueError("max_segments_dp must be >= 1")
        if isinstance(reward_cache_max_size, bool) or reward_cache_max_size < 1:
            raise ValueError("reward_cache_max_size must be >= 1")
        self._embedder = embedder
        self._max_chunk_size = max_chunk_size
        self._min_chunk_size = min_chunk_size
        self._initial_segment_size = initial_segment_size
        self._length_function: Callable[[str], int] = (
            count_tokens if length_function is None else length_function
        )
        self._separators = (
            tuple(separators) if separators is not None else DEFAULT_SEPARATORS
        )
        self._max_segments_dp = max_segments_dp
        self._reward_cache_max_size = reward_cache_max_size
        self._dp_executor = dp_executor
        self._owns_dp_executor = dp_executor is None

    @property
    def max_chunk_size(self) -> int:
        return self._max_chunk_size

    @property
    def min_chunk_size(self) -> int:
        return self._min_chunk_size

    @property
    def max_segments_dp(self) -> int:
        return self._max_segments_dp

    @property
    def reward_cache_max_size(self) -> int:
        return self._reward_cache_max_size

    def _get_dp_executor(self) -> ThreadPoolExecutor:
        if self._dp_executor is None:
            self._dp_executor = ThreadPoolExecutor(
                max_workers=1,
                thread_name_prefix="chunker-dp",
            )
        return self._dp_executor

    async def aclose(self) -> None:
        if self._owns_dp_executor and self._dp_executor is not None:
            executor = self._dp_executor
            self._dp_executor = None
            await asyncio.to_thread(executor.shutdown, wait=True, cancel_futures=True)

    async def split_text(self, text: str) -> list[str]:
        results = await self.split_text_with_metadata(text)
        return [item.text for item in results]

    async def split_text_with_metadata(
        self,
        text: str,
        progress_callback: Callable[[int, int, str], None] | None = None,
        preserve_offsets: bool = False,
    ) -> list[ChunkResult]:
        if not text or not text.strip():
            return []

        segments, segment_positions, preserve_offsets, segment_time = self._segment_text(
            text, preserve_offsets
        )
        if not segments:
            return []
        if len(segments) == 1:
            return self._single_segment_result(
                text, segments[0], segment_positions, preserve_offsets
            )

        self._log_segmentation(text, segments, segment_time)
        if progress_callback:
            progress_callback(1, 5, f"Segmented into {len(segments)} segments")

        large_result = await self._large_document_result(
            text,
            segments,
            segment_positions,
            preserve_offsets,
            progress_callback,
        )
        if large_result is not None:
            return large_result

        if not preserve_offsets:
            segment_positions = self._calculate_segment_positions(text, segments)
        segment_lengths = self._segment_lengths(segments)

        if progress_callback:
            progress_callback(2, 5, f"Generating embeddings for {len(segments)} segments...")
        embeddings, embed_time = await self._embeddings(segments)
        if embeddings is None:
            return self._fallback_chunking(
                segments,
                segment_positions,
                segment_lengths,
                text if preserve_offsets else None,
            )

        if progress_callback:
            progress_callback(3, 5, f"Embeddings complete ({len(embeddings)} vectors)")

        embeddings_box = [embeddings]
        del embeddings
        loop = asyncio.get_running_loop()
        groupings, sim_time, dp_time = await loop.run_in_executor(
            self._get_dp_executor(),
            self._compute_dp_groupings,
            segments,
            embeddings_box,
            segment_lengths,
        )
        if progress_callback:
            progress_callback(4, 5, f"Similarity matrix computed ({len(segments)}x{len(segments)})")
            progress_callback(5, 5, f"Optimization complete ({len(groupings)} chunks)")

        results = self._build_chunk_results(
            segments,
            groupings,
            segment_positions,
            segment_lengths,
            text if preserve_offsets else None,
        )
        self._log_results(results, segments, segment_time + embed_time + sim_time + dp_time)
        return results

    def _compute_dp_groupings(
        self,
        segments: list[str],
        embeddings_box: list[np.ndarray],
        segment_lengths: list[int],
    ) -> tuple[list[tuple[int, int]], float, float]:
        embeddings = embeddings_box.pop()
        similarity_matrix, sim_time = self._similarities(segments, embeddings)
        del embeddings
        groupings, dp_time = self._optimal_groupings(segments, similarity_matrix, segment_lengths)
        del similarity_matrix
        gc.collect()
        logger.debug("[ClusterSemantic] Released similarity matrix and embeddings after DP")
        return groupings, sim_time, dp_time

    def _segment_text(
        self,
        text: str,
        preserve_offsets: bool,
    ) -> tuple[list[str], list[tuple[int, int]], bool, float]:
        start_time = time.perf_counter()
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=self._initial_segment_size,
            chunk_overlap=0,
            separators=self._separators,
            length_function=self._length_function,
        )
        if preserve_offsets:
            try:
                segment_spans = splitter.split_text_with_spans(text)
            except ValueError:
                segments = splitter.split_text(text)
                segment_positions: list[tuple[int, int]] = []
                preserve_offsets = False
            else:
                segments = [segment for segment, _, _ in segment_spans]
                segment_positions = [(start, end) for _, start, end in segment_spans]
        else:
            segments = splitter.split_text(text)
            segment_positions = []
        return segments, segment_positions, preserve_offsets, time.perf_counter() - start_time

    def _single_segment_result(
        self,
        text: str,
        segment: str,
        segment_positions: list[tuple[int, int]],
        preserve_offsets: bool,
    ) -> list[ChunkResult]:
        logger.info(
            "[ClusterSemantic] Single segment document (%s chars), returning as single chunk",
            f"{len(text):,}",
        )
        start_index, end_index = segment_positions[0] if segment_positions else (0, len(segment))
        slice_text = text[start_index:end_index] if preserve_offsets else segment
        return [
            ChunkResult(
                text=slice_text,
                start_index=start_index,
                end_index=end_index,
                token_count=self._length_function(slice_text),
                segment_indices=[0],
                chunk_strategy="cluster-semantic-single",
                verbatim=preserve_offsets,
            )
        ]

    def _log_segmentation(self, text: str, segments: list[str], segment_time: float) -> None:
        logger.info(
            "[ClusterSemantic] Step 1/5 - Segmentation: %s chars -> %d segments (~%d tokens each) in %.2fs",
            f"{len(text):,}",
            len(segments),
            self._initial_segment_size,
            segment_time,
        )

    async def _large_document_result(
        self,
        text: str,
        segments: list[str],
        segment_positions: list[tuple[int, int]],
        preserve_offsets: bool,
        progress_callback: Callable[[int, int, str], None] | None,
    ) -> list[ChunkResult] | None:
        if len(segments) <= self._max_segments_dp:
            return None
        estimated_memory_gb = (len(segments) ** 2 * 4) / (1024**3)
        logger.warning(
            "[ClusterSemantic] OOM PREVENTION: %d segments exceeds max_segments_dp=%d. "
            "Similarity matrix would require ~%.2f GB. Using greedy semantic fallback.",
            len(segments),
            self._max_segments_dp,
            estimated_memory_gb,
        )
        if not preserve_offsets:
            segment_positions = self._calculate_segment_positions(text, segments)
        segment_lengths = [self._length_function(segment) for segment in segments]
        return await self._greedy_semantic_chunking(
            segments,
            segment_positions,
            segment_lengths,
            progress_callback,
            text if preserve_offsets else None,
        )

    def _segment_lengths(self, segments: list[str]) -> list[int]:
        segment_lengths = [self._length_function(segment) for segment in segments]
        total_tokens = sum(segment_lengths)
        avg_tokens = total_tokens / len(segment_lengths)
        logger.info(
            "[ClusterSemantic] Step 2/5 - Token analysis: %s total tokens, avg %.1f tokens/segment, range [%d-%d]",
            f"{total_tokens:,}",
            avg_tokens,
            min(segment_lengths),
            max(segment_lengths),
        )
        return segment_lengths

    async def _call_embedder(self, segments: list[str]) -> np.ndarray:
        embed_array = getattr(self._embedder, "embed_array", None)
        if callable(embed_array):
            raw = await embed_array(segments)
        else:
            embed = getattr(self._embedder, "embed", None)
            raw = await (embed(segments) if callable(embed) else self._embedder(segments))
        if isinstance(raw, np.ndarray):
            return raw if raw.dtype == np.float32 else raw.astype(np.float32, copy=False)
        if not raw:
            return np.empty((0, 0), dtype=np.float32)
        matrix = np.asarray(raw, dtype=np.float32)
        del raw
        return matrix

    async def _embeddings(self, segments: list[str]) -> tuple[np.ndarray | None, float]:
        logger.info(
            "[ClusterSemantic] Step 3/5 - Generating embeddings for %d segments...",
            len(segments),
        )
        embeddings, embed_time = await self._generate_embeddings_for_segments(segments)
        if embeddings is None:
            return None, embed_time
        embed_dim = int(embeddings.shape[1]) if embeddings.ndim == 2 else 0
        rate = len(segments) / embed_time if embed_time > 0 else 0.0
        logger.info(
            "[ClusterSemantic] Step 3/5 - Embeddings complete: %d vectors x %d dims in %.2fs (%.1f segments/sec)",
            int(embeddings.shape[0]),
            embed_dim,
            embed_time,
            rate,
        )
        return embeddings, embed_time

    def _similarities(
        self,
        segments: list[str],
        embeddings: np.ndarray | list[list[float]],
    ) -> tuple[np.ndarray, float]:
        estimated_memory_mb = (len(segments) ** 2 * 4) / (1024**2)
        logger.info(
            "[ClusterSemantic] Step 4/5 - Computing %dx%d similarity matrix (~%.1f MB)...",
            len(segments),
            len(segments),
            estimated_memory_mb,
        )
        sim_start_time = time.perf_counter()
        similarity_matrix = self._compute_similarity_matrix(embeddings)
        sim_time = time.perf_counter() - sim_start_time

        n = len(segments)
        diagonal_sum = float(np.trace(similarity_matrix))
        avg_similarity = (similarity_matrix.sum() - diagonal_sum) / (n * (n - 1))
        logger.info(
            "[ClusterSemantic] Step 4/5 - Similarity matrix complete: avg similarity=%.3f, computed in %.2fs",
            avg_similarity,
            sim_time,
        )
        return similarity_matrix, sim_time

    def _optimal_groupings(
        self,
        segments: list[str],
        similarity_matrix: np.ndarray,
        segment_lengths: list[int],
    ) -> tuple[list[tuple[int, int]], float]:
        logger.info(
            "[ClusterSemantic] Step 5/5 - Running DP optimization (max_chunk=%d, min_chunk=%d)...",
            self._max_chunk_size,
            self._min_chunk_size,
        )
        dp_start_time = time.perf_counter()
        groupings = self._dynamic_programming_chunking(
            segments,
            similarity_matrix,
            segment_lengths,
        )
        dp_time = time.perf_counter() - dp_start_time
        logger.info(
            "[ClusterSemantic] Step 5/5 - DP optimization complete: found %d optimal chunk boundaries in %.2fs",
            len(groupings),
            dp_time,
        )
        return groupings, dp_time

    def _log_results(
        self,
        results: list[ChunkResult],
        segments: list[str],
        total_time: float,
    ) -> None:
        logger.info(
            "[ClusterSemantic] COMPLETE: %d segments -> %d chunks (total: %.2fs)",
            len(segments),
            len(results),
            total_time,
        )
        if results:
            chunk_tokens = [item.token_count for item in results]
            logger.info(
                "[ClusterSemantic] Chunk stats: tokens [%d-%d], avg=%.0f, segments/chunk avg=%.1f",
                min(chunk_tokens),
                max(chunk_tokens),
                sum(chunk_tokens) / len(chunk_tokens),
                len(segments) / len(results),
            )

    async def _generate_embeddings_for_segments(
        self,
        segments: list[str],
    ) -> tuple[np.ndarray | None, float]:
        start = time.perf_counter()
        try:
            embeddings = await self._call_embedder(segments)
            elapsed = time.perf_counter() - start
            row_count = int(embeddings.shape[0]) if embeddings.ndim >= 1 else 0
            if embeddings.ndim != 2 or row_count != len(segments) or embeddings.shape[1] == 0:
                logger.error(
                    "[ClusterSemantic] EMBEDDING MISMATCH: Got %d, expected %d. Falling back to non-semantic chunking.",
                    row_count,
                    len(segments),
                )
                return None, elapsed
            return embeddings, elapsed
        except Exception as exc:
            elapsed = time.perf_counter() - start
            logger.error(
                "[ClusterSemantic] EMBEDDING FAILED after %.2fs: %s. Falling back to non-semantic chunking.",
                elapsed,
                exc,
            )
            return None, elapsed

    def _calculate_segment_positions(
        self,
        text: str,
        segments: list[str],
    ) -> list[tuple[int, int]]:
        positions: list[tuple[int, int]] = []
        current_pos = 0
        for segment in segments:
            segment_stripped = segment.strip()
            if not segment_stripped:
                positions.append((current_pos, current_pos))
                continue
            idx = text.find(segment_stripped, current_pos)
            if idx == -1:
                start = current_pos
                end = min(current_pos + len(segment), len(text))
            else:
                start = idx
                end = idx + len(segment_stripped)
            positions.append((start, end))
            current_pos = end
        return positions

    def _compute_similarity_matrix(
        self,
        embeddings: np.ndarray | list[list[float]],
    ) -> np.ndarray:
        if isinstance(embeddings, np.ndarray) and embeddings.dtype == np.float32:
            emb_matrix = embeddings if embeddings.flags.writeable else embeddings.copy()
        else:
            emb_matrix = np.array(embeddings, dtype=np.float32)
        norms = np.linalg.norm(emb_matrix, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1, norms)
        emb_matrix /= norms
        del norms
        similarity_matrix = np.dot(emb_matrix, emb_matrix.T)
        del emb_matrix
        return similarity_matrix

    def _calculate_chunk_reward(
        self,
        similarity_matrix: np.ndarray,
        start: int,
        end: int,
    ) -> float:
        if end <= start + 1:
            return 0.0
        sub_matrix = similarity_matrix[start:end, start:end]
        total = np.sum(sub_matrix) - np.trace(sub_matrix)
        return float(total / 2.0)

    def _dynamic_programming_chunking(
        self,
        segments: list[str],
        similarity_matrix: np.ndarray,
        segment_lengths: list[int],
    ) -> list[tuple[int, int]]:
        n = len(segments)
        if n == 0:
            return []
        if n == 1:
            return [(0, 1)]

        cumsum = np.empty(n + 1, dtype=np.int64)
        cumsum[0] = 0
        np.cumsum(segment_lengths, dtype=np.int64, out=cumsum[1:])

        dp = np.full(n + 1, -np.inf, dtype=np.float64)
        parent = [-1] * (n + 1)
        dp[0] = 0.0
        running_row_sums = np.zeros(n, dtype=np.float64)
        j_min = 0

        for i in range(1, n + 1):
            limit = int(cumsum[i]) - self._max_chunk_size
            while j_min < i and int(cumsum[j_min]) < limit:
                j_min += 1
            if j_min >= i:
                continue
            if i - 1 > j_min:
                running_row_sums[j_min : i - 1] += 0.5 * (
                    similarity_matrix[j_min : i - 1, i - 1].astype(np.float64, copy=False)
                    + similarity_matrix[i - 1, j_min : i - 1].astype(np.float64, copy=False)
                )
            rewards = np.cumsum(running_row_sums[j_min:i][::-1], dtype=np.float64)[::-1]
            totals = dp[j_min:i] + rewards
            if i < n:
                chunk_tokens = cumsum[i] - cumsum[j_min:i]
                totals = np.where(chunk_tokens >= self._min_chunk_size, totals, -np.inf)
            reversed_totals = totals[::-1]
            best_rev_idx = int(np.argmax(reversed_totals))
            best_total = float(reversed_totals[best_rev_idx])
            if best_total > dp[i]:
                dp[i] = best_total
                parent[i] = i - 1 - best_rev_idx

        if dp[n] == -float("inf"):
            logger.warning(
                "[ClusterSemantic] DP FALLBACK: No valid chunking found with constraints "
                "(max=%d, min=%d). Using greedy grouping.",
                self._max_chunk_size,
                self._min_chunk_size,
            )
            return self._greedy_fallback_chunking(segment_lengths)

        groupings: list[tuple[int, int]] = []
        current = n
        while current > 0:
            prev = parent[current]
            if prev == -1:
                prev = 0
            groupings.append((prev, current))
            current = prev
        groupings.reverse()

        logger.debug("DP found %d chunks with total reward %.4f", len(groupings), float(dp[n]))
        return groupings

    def _greedy_fallback_chunking(
        self,
        segment_lengths: list[int],
    ) -> list[tuple[int, int]]:
        groupings: list[tuple[int, int]] = []
        current_start = 0
        current_tokens = 0
        for i, length in enumerate(segment_lengths):
            if current_tokens + length > self._max_chunk_size and current_start < i:
                groupings.append((current_start, i))
                current_start = i
                current_tokens = length
            else:
                current_tokens += length
        if current_start < len(segment_lengths):
            groupings.append((current_start, len(segment_lengths)))
        logger.info(
            "[ClusterSemantic] Greedy fallback created %d chunks from %d segments",
            len(groupings),
            len(segment_lengths),
        )
        return groupings

    def _build_chunk_results(
        self,
        segments: list[str],
        groupings: list[tuple[int, int]],
        segment_positions: list[tuple[int, int]],
        segment_lengths: list[int],
        source_text: str | None = None,
    ) -> list[ChunkResult]:
        results: list[ChunkResult] = []
        for start, end in groupings:
            char_start = segment_positions[start][0] if segment_positions else 0
            group_segments = segments[start:end]
            fallback_text = " ".join(segment.strip() for segment in group_segments if segment.strip())
            char_end = segment_positions[end - 1][1] if segment_positions else len(fallback_text)
            merged_text = (
                source_text[char_start:char_end] if source_text is not None else fallback_text
            )
            if not merged_text.strip():
                continue
            total_tokens = (
                self._length_function(merged_text)
                if source_text is not None
                else sum(segment_lengths[start:end])
            )
            results.append(
                ChunkResult(
                    text=merged_text,
                    start_index=char_start,
                    end_index=char_end,
                    token_count=total_tokens,
                    segment_indices=list(range(start, end)),
                    verbatim=source_text is not None,
                )
            )
        return results

    def _greedy_merge_by_similarity(
        self,
        n: int,
        segment_lengths: list[int],
        adjacent_sims: Any,
        similarity_threshold: float,
    ) -> list[tuple[int, int]]:
        groupings: list[tuple[int, int]] = []
        current_start = 0
        current_tokens = segment_lengths[0]
        for i in range(1, n):
            tokens_if_merged = current_tokens + segment_lengths[i]
            is_low_similarity = adjacent_sims[i - 1] < similarity_threshold
            exceeds_max = tokens_if_merged > self._max_chunk_size
            should_break = exceeds_max or (
                is_low_similarity and current_tokens >= self._min_chunk_size
            )
            if should_break and current_start < i:
                groupings.append((current_start, i))
                current_start = i
                current_tokens = segment_lengths[i]
            else:
                current_tokens = tokens_if_merged
        if current_start < n:
            groupings.append((current_start, n))
        return groupings

    def _fallback_chunking(
        self,
        segments: list[str],
        segment_positions: list[tuple[int, int]],
        segment_lengths: list[int],
        source_text: str | None = None,
    ) -> list[ChunkResult]:
        logger.warning(
            "[ClusterSemantic] FALLBACK MODE: Using greedy token-based chunking for %d segments.",
            len(segments),
        )
        groupings = self._greedy_fallback_chunking(segment_lengths)
        results = self._build_chunk_results(
            segments, groupings, segment_positions, segment_lengths, source_text
        )
        for result in results:
            result.chunk_strategy = "cluster-semantic-greedy-token"
            result.embedding_degraded = True
        logger.info(
            "[ClusterSemantic] FALLBACK COMPLETE: Created %d chunks without semantic analysis",
            len(results),
        )
        return results

    def _compute_greedy_semantic_groupings(
        self,
        n: int,
        embeddings_box: list[np.ndarray],
        segment_lengths: list[int],
    ) -> list[tuple[int, int]]:
        embeddings = embeddings_box.pop()
        if isinstance(embeddings, np.ndarray) and embeddings.dtype == np.float32:
            emb_matrix = embeddings if embeddings.flags.writeable else embeddings.copy()
        else:
            emb_matrix = np.array(embeddings, dtype=np.float32)
        del embeddings
        norms = np.linalg.norm(emb_matrix, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1, norms)
        emb_matrix /= norms
        del norms
        adjacent_sims = np.sum(emb_matrix[:-1] * emb_matrix[1:], axis=1)
        del emb_matrix
        gc.collect()
        logger.debug(
            "Adjacent similarities computed: min=%.3f, max=%.3f, mean=%.3f",
            adjacent_sims.min(),
            adjacent_sims.max(),
            adjacent_sims.mean(),
        )
        similarity_threshold = float(np.percentile(adjacent_sims, 25))
        logger.debug("Similarity threshold (25th percentile): %.3f", similarity_threshold)
        return self._greedy_merge_by_similarity(
            n, segment_lengths, adjacent_sims, similarity_threshold
        )

    async def _greedy_semantic_chunking(
        self,
        segments: list[str],
        segment_positions: list[tuple[int, int]],
        segment_lengths: list[int],
        progress_callback: Callable[[int, int, str], None] | None = None,
        source_text: str | None = None,
    ) -> list[ChunkResult]:
        n = len(segments)
        logger.info(
            "[ClusterSemantic] GREEDY SEMANTIC MODE: Processing %d segments with O(N) memory",
            n,
        )
        if n == 0:
            return []
        if n == 1:
            start_index, end_index = (
                segment_positions[0] if segment_positions else (0, len(segments[0]))
            )
            slice_text = (
                source_text[start_index:end_index] if source_text is not None else segments[0]
            )
            return [
                ChunkResult(
                    text=slice_text,
                    start_index=start_index,
                    end_index=end_index,
                    token_count=(
                        self._length_function(slice_text)
                        if source_text is not None
                        else segment_lengths[0]
                    ),
                    segment_indices=[0],
                    chunk_strategy="cluster-semantic-greedy-semantic",
                    verbatim=source_text is not None,
                )
            ]

        if progress_callback:
            progress_callback(2, 5, f"Generating embeddings for {n} segments...")

        embeddings, embed_time = await self._generate_embeddings_for_segments(segments)
        if embeddings is None:
            return self._fallback_chunking(
                segments, segment_positions, segment_lengths, source_text
            )

        logger.info(
            "[ClusterSemantic] Greedy mode embeddings complete: %d vectors in %.2fs",
            n,
            embed_time,
        )
        if progress_callback:
            progress_callback(3, 5, f"Embeddings complete ({n} vectors)")
            progress_callback(4, 5, "Computing adjacent similarities...")

        embeddings_box = [embeddings]
        del embeddings
        loop = asyncio.get_running_loop()
        groupings = await loop.run_in_executor(
            self._get_dp_executor(),
            self._compute_greedy_semantic_groupings,
            n,
            embeddings_box,
            segment_lengths,
        )

        if progress_callback:
            progress_callback(5, 5, f"Optimization complete ({len(groupings)} chunks)")

        results = self._build_chunk_results(
            segments, groupings, segment_positions, segment_lengths, source_text
        )
        for result in results:
            result.chunk_strategy = "cluster-semantic-greedy-semantic"
        logger.info(
            "[ClusterSemantic] GREEDY SEMANTIC COMPLETE: %d segments -> %d chunks",
            n,
            len(results),
        )
        if results:
            chunk_tokens = [item.token_count for item in results]
            logger.info(
                "[ClusterSemantic] Greedy chunk stats: tokens [%d-%d], avg=%.0f",
                min(chunk_tokens),
                max(chunk_tokens),
                sum(chunk_tokens) / len(chunk_tokens),
            )
        return results
