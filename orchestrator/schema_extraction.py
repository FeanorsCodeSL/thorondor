"""Values that a model proposes for a caller's schema, accepted only with exact evidence."""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

from .clients.structured_extractor import StructuredModelResult
from .models import FetchResult
from .outcome_codes import FetchOutcomeCode
from .schema_contract import (
    MAX_EXTRACTION_FIELDS,
    MAX_EXTRACTION_PATH_CHARS,
    MAX_EXTRACTION_VALIDATION_FAILURES,
    scalar_fields,
    validate_extracted_value,
)
from .structured_models import (
    StructuredExtraction,
    StructuredMarkdownReference,
    StructuredModelUsage,
    StructuredSchemaField,
    StructuredValidationFailure,
)
from .url_identity import DocumentIdentity, build_document_identity, evidence_id_for

if TYPE_CHECKING:
    from .pipeline import PipelineDeps


def _normalized_evidence_text(value: object) -> str:
    return " ".join(str(value).split()).casefold()


def _evidence_supports_value(value: object, excerpt: str) -> bool:
    if value is None or not isinstance(value, (str, int, float, bool)):
        return False
    if isinstance(value, float) and not math.isfinite(value):
        return False
    normalized_excerpt = _normalized_evidence_text(excerpt)
    if isinstance(value, bool):
        candidates = ("true" if value else "false",)
    elif isinstance(value, float) and value.is_integer():
        candidates = (str(value), str(int(value)))
    else:
        candidates = (str(value),)
    return any(
        normalized and normalized in normalized_excerpt
        for normalized in (_normalized_evidence_text(candidate) for candidate in candidates)
    )


def _replace_schema_extraction(
    result: FetchResult, extraction: StructuredExtraction
) -> FetchResult:
    result.structured = [
        extraction if item.format == "json_schema" else item
        for item in result.structured
    ]
    return result


def _model_usage(model_result: StructuredModelResult) -> StructuredModelUsage:
    return StructuredModelUsage(
        prompt_bytes=model_result.prompt_bytes,
        output_bytes=model_result.output_bytes,
        input_tokens=model_result.input_tokens,
        output_tokens=model_result.output_tokens,
    )


def _model_failure_extraction(
    document_id: str,
    reason: str,
    usage: StructuredModelUsage,
) -> StructuredExtraction:
    unavailable = reason == "model_unavailable"
    return StructuredExtraction(
        format="json_schema",
        status="unsupported" if unavailable else "model_failed",
        document_id=None if unavailable else document_id,
        validation_failures=[StructuredValidationFailure(path="", code=reason)],
        model_usage=usage,
    )


def _schema_field(
    path: str,
    value: object,
    evidence: dict[str, str],
    markdown: str,
    identity: DocumentIdentity,
) -> tuple[StructuredSchemaField | None, StructuredValidationFailure | None]:
    if len(path) > MAX_EXTRACTION_PATH_CHARS:
        return None, StructuredValidationFailure(
            path=path[:MAX_EXTRACTION_PATH_CHARS],
            code="field_limit_exceeded",
        )
    if value is None or not isinstance(value, (str, int, float, bool)):
        return None, None
    if isinstance(value, float) and not math.isfinite(value):
        return None, None
    excerpt = evidence.get(path)
    if not excerpt:
        return None, StructuredValidationFailure(path=path, code="evidence_missing")
    start = markdown.find(excerpt)
    if start < 0:
        return None, StructuredValidationFailure(path=path, code="evidence_not_found")
    if not _evidence_supports_value(value, excerpt):
        return None, StructuredValidationFailure(path=path, code="evidence_value_mismatch")
    end = start + len(excerpt)
    source = StructuredMarkdownReference(
        document_id=identity.document_id,
        cleaned_markdown_sha256=identity.cleaned_markdown_sha256,
        final_url=str(identity.final_url),
        start_index=start,
        end_index=end,
        evidence_id=evidence_id_for(
            identity.final_url,
            identity.cleaned_markdown_sha256,
            start,
            end,
        ),
    )
    return StructuredSchemaField(path=path, value=value, source=source), None


def _validated_schema_extraction(
    extraction_schema: dict[str, object],
    model_result: StructuredModelResult,
    markdown: str,
    identity: DocumentIdentity,
    usage: StructuredModelUsage,
) -> StructuredExtraction:
    data = model_result.data or {}
    failures = [
        StructuredValidationFailure(path=path[:MAX_EXTRACTION_PATH_CHARS], code=code)
        for path, code in validate_extracted_value(extraction_schema, data)
    ]
    fields = []
    scalar_values = scalar_fields(data)
    if len(scalar_values) > MAX_EXTRACTION_FIELDS:
        failures.insert(
            0,
            StructuredValidationFailure(path="", code="field_limit_exceeded")
        )
    for path, value in scalar_values[:MAX_EXTRACTION_FIELDS]:
        field, failure = _schema_field(
            path,
            value,
            model_result.evidence,
            markdown,
            identity,
        )
        if failure is not None:
            failures.append(failure)
        if field is not None:
            fields.append(field)
    validation_failed = bool(failures)
    return StructuredExtraction(
        format="json_schema",
        status="validation_failed" if validation_failed else "ok",
        document_id=identity.document_id,
        data=None if validation_failed else data,
        fields=[] if validation_failed else fields,
        validation_failures=failures[:MAX_EXTRACTION_VALIDATION_FAILURES],
        model_usage=usage,
    )


async def apply_schema_extraction(
    result: FetchResult,
    markdown: str | None,
    extraction_schema: dict[str, object] | None,
    deps: PipelineDeps,
) -> FetchResult:
    if extraction_schema is None or not any(
        item.format == "json_schema" for item in result.structured
    ):
        return result
    if (
        result.outcome != FetchOutcomeCode.CONTENT.value
        or not markdown
    ):
        return result
    final_url = result.final_url or result.requested_url
    identity = build_document_identity(final_url, markdown)
    try:
        model_result = await deps.structured_extractor.extract(markdown, extraction_schema)
    except Exception:
        return _replace_schema_extraction(
            result,
            _model_failure_extraction(
                identity.document_id,
                "model_error",
                StructuredModelUsage(),
            ),
        )
    usage = _model_usage(model_result)
    if model_result.reason is not None:
        extraction = _model_failure_extraction(
            identity.document_id,
            model_result.reason,
            usage,
        )
    else:
        extraction = _validated_schema_extraction(
            extraction_schema,
            model_result,
            markdown,
            identity,
            usage,
        )
    return _replace_schema_extraction(result, extraction)
