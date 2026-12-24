import re
from collections.abc import Callable, Sequence

from ..text_tokens import count_tokens

LEGACY_SEPARATORS: tuple[str, ...] = (
    "\n\n",
    "\n",
    ". ",
    "! ",
    "? ",
    "; ",
    ", ",
    " ",
    "",
)

CJK_SEPARATORS: tuple[str, ...] = (
    "。",
    "！",
    "？",
    "；",
    "、",
    "，",
)

DEFAULT_SEPARATORS: tuple[str, ...] = (
    "\n\n",
    "\n",
    ". ",
    "! ",
    "? ",
    "; ",
    ", ",
    *CJK_SEPARATORS,
    " ",
    "",
)


class RecursiveCharacterTextSplitter:
    def __init__(
        self,
        chunk_size: int = 50,
        chunk_overlap: int = 0,
        separators: Sequence[str] | None = None,
        length_function: Callable[[str], int] | None = None,
    ) -> None:
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.separators = (
            list(separators) if separators is not None else list(DEFAULT_SEPARATORS)
        )
        self.length_function: Callable[[str], int] = (
            count_tokens if length_function is None else length_function
        )

    @property
    def _keep_separator(self) -> bool:
        return True

    def split_text(self, text: str) -> list[str]:
        if not text or not text.strip():
            return []
        return self._split_text_recursive(text, self.separators)

    def split_text_with_spans(self, text: str) -> list[tuple[str, int, int]]:
        segments = self.split_text(text)
        spans: list[tuple[str, int, int]] = []
        offset = 0
        for segment in segments:
            end = offset + len(segment)
            if text[offset:end] != segment:
                raise ValueError("splitter produced a non-contiguous segment")
            spans.append((text[offset:end], offset, end))
            offset = end
        if offset != len(text):
            raise ValueError("splitter did not preserve the complete source")
        return spans

    def _split_text_recursive(
        self,
        text: str,
        separators: list[str],
    ) -> list[str]:
        final_chunks: list[str] = []
        separator, new_separators = self._find_best_separator(text, separators)
        splits = self._split_with_separator(text, separator) if separator else list(text)

        good_splits: list[str] = []
        for split in splits:
            if not split:
                continue
            if self.length_function(split) <= self.chunk_size:
                good_splits.append(split)
            else:
                if good_splits:
                    final_chunks.extend(self._merge_splits(good_splits, separator))
                    good_splits = []
                if new_separators:
                    final_chunks.extend(self._split_text_recursive(split, new_separators))
                else:
                    final_chunks.extend(self._force_split_by_size(split))

        if good_splits:
            final_chunks.extend(self._merge_splits(good_splits, separator))

        return final_chunks

    def _find_best_separator(
        self,
        text: str,
        separators: list[str],
    ) -> tuple[str, list[str]]:
        default = separators[-1] if separators else ""
        for index, separator in enumerate(separators):
            if separator == "":
                return separator, []
            if separator in text:
                return separator, separators[index + 1 :]
        return default, []

    def _split_with_separator(
        self,
        text: str,
        separator: str,
    ) -> list[str]:
        if not separator:
            return [text]
        if not self._keep_separator:
            return text.split(separator)
        pattern = f"({re.escape(separator)})"
        parts = re.split(pattern, text)
        result: list[str] = []
        for index in range(0, len(parts), 2):
            piece = parts[index]
            if index + 1 < len(parts):
                piece += parts[index + 1]
            if piece:
                result.append(piece)
        return result

    def _merge_splits(
        self,
        splits: list[str],
        _separator: str,
    ) -> list[str]:
        if not splits:
            return []
        merged_chunks: list[str] = []
        current_chunk: list[str] = []
        current_length = 0

        for split in splits:
            split_length = self.length_function(split)
            if current_length + split_length > self.chunk_size and current_chunk:
                merged_chunks.append("".join(current_chunk))
                if self.chunk_overlap > 0:
                    current_chunk = self._get_overlap(current_chunk)
                    current_length = sum(self.length_function(item) for item in current_chunk)
                else:
                    current_chunk = []
                    current_length = 0
            current_chunk.append(split)
            current_length += split_length

        if current_chunk:
            merged_chunks.append("".join(current_chunk))

        return merged_chunks

    def _get_overlap(self, chunks: list[str]) -> list[str]:
        if not chunks or self.chunk_overlap <= 0:
            return []
        overlap_pieces: list[str] = []
        overlap_length = 0
        for chunk in reversed(chunks):
            chunk_length = self.length_function(chunk)
            if overlap_length + chunk_length <= self.chunk_overlap:
                overlap_pieces.insert(0, chunk)
                overlap_length += chunk_length
            else:
                break
        return overlap_pieces

    def _force_split_by_size(self, text: str) -> list[str]:
        chunks: list[str] = []
        chars_per_token = max(1, len(text) // max(1, self.length_function(text)))
        target_chars = self.chunk_size * chars_per_token
        start = 0
        while start < len(text):
            end = min(start + target_chars, len(text))
            if end < len(text):
                space_idx = text.rfind(" ", start, end)
                if space_idx > start:
                    end = space_idx + 1
            chunks.append(text[start:end])
            start = end
        return chunks
