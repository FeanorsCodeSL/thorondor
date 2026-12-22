# Schema extraction
[Page fetch](README.md) · [System specification](../README.md)

How the structured format `json_schema` turns a page into an object that matches the caller's schema, and when the result is refused. Read this page before you change `orchestrator/schema_contract.py`, `orchestrator/clients/structured_extractor.py` or the evidence check in `orchestrator/schema_extraction.py`. The rules shared by all formats are in [Structured formats](structured-formats.md).

A language model proposes the values and Thorondor checks them. The model is the one that `LLM_ENDPOINT`, `LLM_MODEL` and `LLM_API_KEY` configure for query planning; there is no separate setting. `LLM_ENDPOINT` and `LLM_MODEL` must both have a value. Otherwise the `json_schema` entry of a `content` page has the status `unsupported` with the failure `model_unavailable`, and the rest of the fetch is unaffected.

## The schema

`validate_extraction_schema` accepts a small subset of JSON Schema and refuses the request otherwise:

- The root type is `object`. A type is one of `object`, `array`, `string`, `number`, `integer` or `boolean`.
- The only keywords are `type`, `properties`, `required`, `items`, `description` and `enum`. References, combinators, patterns and every other keyword are refused.
- An object needs `properties`, and an array needs `items`. An `enum` holds scalar values of the node's type.
- Limits: 16,384 bytes, 5 levels, 32 properties in total, 32 values per `enum`, 1,024 bytes per description and 128 characters per property name.

## Flow

1. The page must be `content` with cleaned Markdown. For any other page the entry is `unsupported`.
2. `LlmStructuredExtractor` sends one request to `<LLM_ENDPOINT>/v1/chat/completions` with a fixed system instruction. The schema and the cleaned Markdown go in the user message, with the Markdown labelled as untrusted page text. No HTML is sent.
3. The model answers with one JSON object: `data`, and `evidence`, which maps the JSON Pointer of each scalar value to an excerpt of the page.
4. `validate_extracted_value` checks `data` against the schema. A property that the schema does not name is a failure.
5. Each scalar value needs an excerpt that occurs in the cleaned Markdown character for character and that contains the value. This second comparison ignores case and extra white space.
6. When every check passes, the status is `ok`: the entry holds `data`, and one field per scalar value with its range in the cleaned Markdown and its evidence ID. [Search](../search/README.md) defines the document ID and the evidence ID.
7. When one check fails, the status is `validation_failed`: the entry holds only the failures, and no value from the model.

## Failures

| Status | Failure codes |
|---|---|
| `unsupported` | `model_unavailable` |
| `model_failed` | `model_timeout`, `model_error`, `prompt_too_large`, `output_too_large`, `malformed_output` |
| `validation_failed` | `type_mismatch`, `enum_mismatch`, `required_missing`, `additional_property`, `evidence_missing`, `evidence_not_found`, `evidence_value_mismatch`, `field_limit_exceeded`, `response_budget_exceeded` |

The outcome of the page stays `content` in all of these cases. `response_budget_exceeded` means that the valid result did not fit in the response and was dropped as a whole.

## Limits

| Limit | Value |
|---|---|
| URLs per fetch, and pages per crawl | 4 |
| Prompt: instruction, schema and Markdown | 131,072 bytes; a longer page is `prompt_too_large` and is not cut |
| Model output | 65,536 bytes, and 4,096 tokens requested |
| Scalar values | 32 |
| Evidence | The first 64 excerpts, each up to 4,096 characters |
| Failures reported | 32 |
| Deadline | 20 seconds per page, the wait for a slot included |
| Concurrent model requests | 4 in the process, for fetch and crawl together |

These values are constants of `orchestrator/schema_contract.py`, not settings. The evidence check proves that a value occurs in the excerpt, not that the page means what the value says: `5` is accepted for an excerpt that contains `50`.

## Decision

- [Model output needs exact evidence](../../adr/0214-model-output-needs-exact-evidence.md)
- [Schema extraction is all or nothing](../../adr/0215-schema-extraction-is-all-or-nothing.md)
- [Extraction schemas use a small closed subset](../../adr/0216-extraction-schemas-use-a-small-closed-subset.md)
- [Schema extraction uses the planner's model](../../adr/0217-schema-extraction-uses-the-planners-model.md)
- [Extraction model calls have fixed limits](../../adr/0218-extraction-model-calls-have-fixed-limits.md)
