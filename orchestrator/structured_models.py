"""Pydantic wire models for the structured output of a page."""
import json
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator
from thorondor_contracts import MAX_FETCH_URL_BYTES, StructuredFormat

from .schema_contract import (
    MAX_EXTRACTION_FIELDS,
    MAX_EXTRACTION_PATH_CHARS,
    MAX_EXTRACTION_VALIDATION_FAILURES,
)
from .url_identity import SHA256_PATTERN

MAX_STRUCTURED_LINKS = 100
MAX_STRUCTURED_TABLES = 20
MAX_STRUCTURED_TABLE_ROWS = 100
MAX_STRUCTURED_TABLE_CELLS = 1000
MAX_STRUCTURED_DOCUMENTS = 16
MAX_STRUCTURED_DOCUMENT_FIELDS = 16
MAX_STRUCTURED_TEXT_CHARS = 4096
MAX_STRUCTURED_SOURCE_BYTES = 1_048_576


class StructuredSourceReference(BaseModel):
    document_id: str = Field(pattern=SHA256_PATTERN)
    cleaned_markdown_sha256: str = Field(pattern=SHA256_PATTERN)
    source_html_sha256: str = Field(pattern=SHA256_PATTERN)
    final_url: str = Field(max_length=MAX_FETCH_URL_BYTES)
    start_index: int = Field(ge=0)
    end_index: int = Field(gt=0)

    @model_validator(mode="after")
    def validate_span(self) -> "StructuredSourceReference":
        if self.end_index <= self.start_index:
            raise ValueError("structured source span must be non-empty")
        return self


class StructuredLink(BaseModel):
    url: str = Field(max_length=MAX_FETCH_URL_BYTES)
    text: str = Field(max_length=MAX_STRUCTURED_TEXT_CHARS)
    title: str | None = Field(default=None, max_length=MAX_STRUCTURED_TEXT_CHARS)
    rel: list[Annotated[str, Field(max_length=128)]] = Field(default_factory=list, max_length=16)
    kind: Literal["internal", "external"]
    source: StructuredSourceReference
    provenance: Literal["external_web"] = "external_web"
    trust: Literal["untrusted"] = "untrusted"


class StructuredTableCell(BaseModel):
    text: str = Field(max_length=MAX_STRUCTURED_TEXT_CHARS)
    header: bool = False
    row_span: int = Field(default=1, ge=1, le=100)
    column_span: int = Field(default=1, ge=1, le=100)
    source: StructuredSourceReference
    provenance: Literal["external_web"] = "external_web"
    trust: Literal["untrusted"] = "untrusted"


class StructuredTable(BaseModel):
    caption: str | None = Field(default=None, max_length=MAX_STRUCTURED_TEXT_CHARS)
    rows: list[list[StructuredTableCell]] = Field(max_length=MAX_STRUCTURED_TABLE_ROWS)
    source: StructuredSourceReference
    provenance: Literal["external_web"] = "external_web"
    trust: Literal["untrusted"] = "untrusted"


class StructuredDocumentField(BaseModel):
    name: Literal[
        "name",
        "description",
        "author",
        "date_published",
        "date_modified",
        "url",
        "sku",
        "brand",
        "availability",
        "price",
        "price_currency",
    ]
    value: str = Field(max_length=MAX_STRUCTURED_TEXT_CHARS)
    source: StructuredSourceReference
    provenance: Literal["external_web"] = "external_web"
    trust: Literal["untrusted"] = "untrusted"


class StructuredDocument(BaseModel):
    kind: Literal["article", "product"]
    fields: list[StructuredDocumentField] = Field(
        min_length=1,
        max_length=MAX_STRUCTURED_DOCUMENT_FIELDS,
    )
    source: StructuredSourceReference
    provenance: Literal["external_web"] = "external_web"
    trust: Literal["untrusted"] = "untrusted"


class StructuredMarkdownReference(BaseModel):
    document_id: str = Field(pattern=SHA256_PATTERN)
    cleaned_markdown_sha256: str = Field(pattern=SHA256_PATTERN)
    final_url: str = Field(max_length=MAX_FETCH_URL_BYTES)
    start_index: int = Field(ge=0)
    end_index: int = Field(gt=0)
    evidence_id: str = Field(pattern=SHA256_PATTERN)

    @model_validator(mode="after")
    def validate_span(self) -> "StructuredMarkdownReference":
        if self.end_index <= self.start_index:
            raise ValueError("structured Markdown span must be non-empty")
        return self


class StructuredSchemaField(BaseModel):
    path: str = Field(max_length=MAX_EXTRACTION_PATH_CHARS)
    value: str | int | float | bool
    source: StructuredMarkdownReference | None = None
    provenance: Literal["external_web"] = "external_web"
    trust: Literal["untrusted"] = "untrusted"


class StructuredValidationFailure(BaseModel):
    path: str = Field(max_length=MAX_EXTRACTION_PATH_CHARS)
    code: Literal[
        "type_mismatch",
        "enum_mismatch",
        "required_missing",
        "additional_property",
        "evidence_missing",
        "evidence_not_found",
        "evidence_value_mismatch",
        "model_unavailable",
        "model_timeout",
        "model_error",
        "prompt_too_large",
        "output_too_large",
        "malformed_output",
        "field_limit_exceeded",
        "response_budget_exceeded",
    ]


class StructuredModelUsage(BaseModel):
    prompt_bytes: int = Field(default=0, ge=0)
    output_bytes: int = Field(default=0, ge=0)
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)


class StructuredExtraction(BaseModel):
    format: StructuredFormat
    status: Literal[
        "ok",
        "empty",
        "truncated",
        "unsupported",
        "validation_failed",
        "model_failed",
    ]
    document_id: str | None = Field(default=None, pattern=SHA256_PATTERN)
    links: list[StructuredLink] = Field(default_factory=list, max_length=MAX_STRUCTURED_LINKS)
    tables: list[StructuredTable] = Field(default_factory=list, max_length=MAX_STRUCTURED_TABLES)
    documents: list[StructuredDocument] = Field(
        default_factory=list,
        max_length=MAX_STRUCTURED_DOCUMENTS,
    )
    data: dict[str, object] | None = None
    fields: list[StructuredSchemaField] = Field(
        default_factory=list,
        max_length=MAX_EXTRACTION_FIELDS,
    )
    validation_failures: list[StructuredValidationFailure] = Field(
        default_factory=list,
        max_length=MAX_EXTRACTION_VALIDATION_FAILURES,
    )
    model_usage: StructuredModelUsage | None = None
    omitted_items: int = Field(default=0, ge=0)
    omitted_source_bytes: int = Field(default=0, ge=0)
    provenance: Literal["external_web"] = "external_web"
    trust: Literal["untrusted"] = "untrusted"
    schema_version: Literal["thorondor.structured.v1"] = "thorondor.structured.v1"

    @model_validator(mode="after")
    def validate_payload(self) -> "StructuredExtraction":
        payloads = {
            "links": bool(self.links),
            "tables": bool(self.tables),
            "json_ld": bool(self.documents),
            "json_schema": self.data is not None or bool(self.fields),
        }
        self._validate_format_payloads(payloads)
        self._validate_data()
        self._validate_document(payloads)
        self._validate_sources(self._sources())
        self._validate_table_size()
        self._validate_markdown_sources()
        return self

    def _validate_format_payloads(self, payloads: dict[str, bool]) -> None:
        if any(present for name, present in payloads.items() if name != self.format):
            raise ValueError("structured extraction cannot contain another format payload")
        if self.format != "json_schema" and (
            self.validation_failures or self.model_usage is not None
        ):
            raise ValueError("only json_schema extraction can contain model diagnostics")
        if self.format != "json_schema" and self.status in {
            "validation_failed",
            "model_failed",
        }:
            raise ValueError("only json_schema extraction can use model statuses")
        if self.format == "json_schema" and self.status in {"empty", "truncated"}:
            raise ValueError("json_schema extraction cannot use deterministic statuses")
        if self.format == "json_schema" and self.status == "ok":
            self._validate_successful_schema()
        if self.status in {"validation_failed", "model_failed"} and not self.validation_failures:
            raise ValueError("failed structured extraction requires validation failures")

    def _validate_successful_schema(self) -> None:
        if self.data is None or self.validation_failures:
            raise ValueError("successful json_schema extraction requires valid data")
        if any(field.source is None for field in self.fields):
            raise ValueError("successful json_schema fields require evidence")

    def _validate_data(self) -> None:
        if self.data is None:
            return
        from .schema_contract import MAX_EXTRACTION_OUTPUT_BYTES

        try:
            data_bytes = len(
                json.dumps(
                    self.data,
                    allow_nan=False,
                    ensure_ascii=False,
                    separators=(",", ":"),
                ).encode("utf-8")
            )
        except (TypeError, ValueError, RecursionError) as exc:
            raise ValueError("structured schema data must be bounded JSON") from exc
        if data_bytes > MAX_EXTRACTION_OUTPUT_BYTES:
            raise ValueError("structured schema data exceeds the output byte limit")

    def _validate_document(self, payloads: dict[str, bool]) -> None:
        if self.status == "unsupported":
            if self.document_id is not None or any(payloads.values()):
                raise ValueError("unsupported structured extraction cannot claim source data")
        elif self.document_id is None:
            raise ValueError("supported structured extraction requires document_id")

    def _sources(self) -> list[StructuredSourceReference]:
        sources = [link.source for link in self.links]
        for table in self.tables:
            sources.append(table.source)
            sources.extend(cell.source for row in table.rows for cell in row)
        for document in self.documents:
            sources.append(document.source)
            sources.extend(field.source for field in document.fields)
        return sources

    def _validate_sources(self, sources: list[StructuredSourceReference]) -> None:
        if any(source.document_id != self.document_id for source in sources):
            raise ValueError("structured source references must match document_id")
        if sources:
            source_identity = (
                sources[0].cleaned_markdown_sha256,
                sources[0].source_html_sha256,
                sources[0].final_url,
            )
            if any(
                (
                    source.cleaned_markdown_sha256,
                    source.source_html_sha256,
                    source.final_url,
                )
                != source_identity
                for source in sources[1:]
            ):
                raise ValueError("structured source references must identify one source")

    def _validate_table_size(self) -> None:
        cell_count = sum(len(row) for table in self.tables for row in table.rows)
        if cell_count > MAX_STRUCTURED_TABLE_CELLS:
            raise ValueError("structured tables exceed the aggregate cell limit")

    def _validate_markdown_sources(self) -> None:
        markdown_sources = [field.source for field in self.fields if field.source is not None]
        if any(source.document_id != self.document_id for source in markdown_sources):
            raise ValueError("structured Markdown references must match document_id")
        if markdown_sources and any(
            (
                source.cleaned_markdown_sha256,
                source.final_url,
            )
            != (
                markdown_sources[0].cleaned_markdown_sha256,
                markdown_sources[0].final_url,
            )
            for source in markdown_sources[1:]
        ):
            raise ValueError("structured Markdown references must identify one source")
