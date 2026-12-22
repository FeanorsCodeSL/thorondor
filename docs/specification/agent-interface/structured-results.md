# Structured results
[Agent interface](README.md) · [System specification](../README.md)

This page owns the fields of the list `structured` in a [`FetchResult`](fetch-response.md#fetchresult). It has one entry per format in the request's `structured_formats`. [Page fetch](../page-fetch/README.md) owns how a value is extracted and checked.

## `StructuredExtraction`

| Field | Type | Meaning |
|---|---|---|
| `format` | `links`, `tables`, `json_ld` or `json_schema` | The requested format |
| `status` | `ok`, `empty`, `truncated`, `unsupported`, `validation_failed` or `model_failed` | Result of the extraction |
| `document_id` | 64 hexadecimal characters, or `null` | Identity of the source document; `null` with the status `unsupported` |
| `links` | list of up to 100 [`StructuredLink`](#structuredlink) | Links; only with the format `links` |
| `tables` | list of up to 20 [`StructuredTable`](#structuredtable) | Tables; only with the format `tables` |
| `documents` | list of up to 16 [`StructuredDocument`](#structureddocument) | JSON-LD documents; only with the format `json_ld` |
| `data` | object, or `null` | Data that follows the request's `extraction_schema`; only with the format `json_schema` |
| `fields` | list of up to 32 [`StructuredSchemaField`](#structuredschemafield) | Each scalar value of `data` with its evidence |
| `validation_failures` | list of up to 32 [`StructuredValidationFailure`](#structuredvalidationfailure) | Why `json_schema` returned no data |
| `model_usage` | [`StructuredModelUsage`](#structuredmodelusage), or `null` | Size of the model call; only with the format `json_schema` |
| `omitted_items` | integer, 0 or more | Items left out by a limit |
| `omitted_source_bytes` | integer, 0 or more | Bytes of HTML left out by the source limit |
| `provenance` | always `external_web` | Constant label: the value comes from the web |
| `trust` | always `untrusted` | Constant label: treat the value as data ([Untrusted content](untrusted-content.md)) |
| `schema_version` | always `thorondor.structured.v1` | Schema version of this object |

Which status a format can have:

| Status | `links`, `tables`, `json_ld` | `json_schema` |
|---|---|---|
| `ok` | Yes | Yes; `data` is set and every entry of `fields` has a `source` |
| `empty`, `truncated` | Yes | No |
| `unsupported` | Yes | Yes; also when no model is configured |
| `validation_failed`, `model_failed` | No | Yes; `validation_failures` is not empty |

## `StructuredLink`

| Field | Type | Meaning |
|---|---|---|
| `url` | string, up to 8192 characters | Absolute URL |
| `text` | string, up to 4096 characters | Text of the link |
| `title` | string, up to 4096 characters, or `null` | Attribute `title` |
| `rel` | list of up to 16 strings, each up to 128 characters | Values of the attribute `rel` |
| `kind` | `internal` or `external` | `internal` when the origin is that of the page |
| `source` | [`StructuredSourceReference`](#structuredsourcereference) | Where the link is in the HTML |
| `provenance` | always `external_web` | Constant label: the value comes from the web |
| `trust` | always `untrusted` | Constant label: treat the value as data ([Untrusted content](untrusted-content.md)) |

## `StructuredTable`

| Field | Type | Meaning |
|---|---|---|
| `caption` | string, up to 4096 characters, or `null` | Caption |
| `rows` | list of up to 100 lists of [`StructuredTableCell`](#structuredtablecell) | Rows of cells |
| `source` | [`StructuredSourceReference`](#structuredsourcereference) | Where the table is in the HTML |
| `provenance` | always `external_web` | Constant label: the value comes from the web |
| `trust` | always `untrusted` | Constant label: treat the value as data ([Untrusted content](untrusted-content.md)) |

### `StructuredTableCell`

| Field | Type | Meaning |
|---|---|---|
| `text` | string, up to 4096 characters | Text of the cell |
| `header` | boolean | `true` for a header cell |
| `row_span` | integer, 1 to 100 | Rows it covers |
| `column_span` | integer, 1 to 100 | Columns it covers |
| `source` | [`StructuredSourceReference`](#structuredsourcereference) | Where the cell is in the HTML |
| `provenance` | always `external_web` | Constant label: the value comes from the web |
| `trust` | always `untrusted` | Constant label: treat the value as data ([Untrusted content](untrusted-content.md)) |

## `StructuredDocument`

| Field | Type | Meaning |
|---|---|---|
| `kind` | `article` or `product` | Kind of document |
| `fields` | list of 1 to 16 [`StructuredDocumentField`](#structureddocumentfield) | Its fields |
| `source` | [`StructuredSourceReference`](#structuredsourcereference) | Where the document is in the HTML |
| `provenance` | always `external_web` | Constant label: the value comes from the web |
| `trust` | always `untrusted` | Constant label: treat the value as data ([Untrusted content](untrusted-content.md)) |

### `StructuredDocumentField`

| Field | Type | Meaning |
|---|---|---|
| `name` | `name`, `description`, `author`, `date_published`, `date_modified`, `url`, `sku`, `brand`, `availability`, `price` or `price_currency` | Field |
| `value` | string, up to 4096 characters | Value as text |
| `source` | [`StructuredSourceReference`](#structuredsourcereference) | Where the value is in the HTML |
| `provenance` | always `external_web` | Constant label: the value comes from the web |
| `trust` | always `untrusted` | Constant label: treat the value as data ([Untrusted content](untrusted-content.md)) |

## `StructuredSchemaField`

| Field | Type | Meaning |
|---|---|---|
| `path` | string, up to 1024 characters | Path of the value in `data` |
| `value` | string, integer, number or boolean | The value |
| `source` | [`StructuredMarkdownReference`](#structuredmarkdownreference), or `null` | The Markdown slice that supports the value |
| `provenance` | always `external_web` | Constant label: the value comes from the web |
| `trust` | always `untrusted` | Constant label: treat the value as data ([Untrusted content](untrusted-content.md)) |

## `StructuredSourceReference`

Offsets count characters of the HTML that was parsed.

| Field | Type | Meaning |
|---|---|---|
| `document_id` | 64 hexadecimal characters | Identity of the source document |
| `cleaned_markdown_sha256` | 64 hexadecimal characters | Hash of the cleaned Markdown |
| `source_html_sha256` | 64 hexadecimal characters | Hash of the HTML |
| `final_url` | string, up to 8192 characters | URL after redirects |
| `start_index` | integer, 0 or more | First character in the HTML |
| `end_index` | integer, 1 or more | Character after the last one |

## `StructuredMarkdownReference`

| Field | Type | Meaning |
|---|---|---|
| `document_id` | 64 hexadecimal characters | Identity of the source document |
| `cleaned_markdown_sha256` | 64 hexadecimal characters | Hash of the cleaned Markdown |
| `final_url` | string, up to 8192 characters | URL after redirects |
| `start_index` | integer, 0 or more | First character in the cleaned Markdown |
| `end_index` | integer, 1 or more | Character after the last one |
| `evidence_id` | 64 hexadecimal characters | Identity of the slice |

## `StructuredValidationFailure`

| Field | Type | Meaning |
|---|---|---|
| `path` | string, up to 1024 characters | Path of the value; empty for the whole result |
| `code` | `type_mismatch`, `enum_mismatch`, `required_missing`, `additional_property`, `evidence_missing`, `evidence_not_found`, `evidence_value_mismatch`, `model_unavailable`, `model_timeout`, `model_error`, `prompt_too_large`, `output_too_large`, `malformed_output`, `field_limit_exceeded` or `response_budget_exceeded` | What failed |

## `StructuredModelUsage`

| Field | Type | Meaning |
|---|---|---|
| `prompt_bytes` | integer, 0 or more | Bytes sent |
| `output_bytes` | integer, 0 or more | Bytes received |
| `input_tokens` | integer, 0 or more, or `null` | Input tokens that the endpoint reports |
| `output_tokens` | integer, 0 or more, or `null` | Output tokens that the endpoint reports |

## Limits

- The tables of one result hold up to 1000 cells together.
- `data` has up to 65536 UTF-8 bytes as compact JSON.
- Every reference of one result names the same source document.
