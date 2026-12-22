# Target watches
[Page fetch](README.md) · [System specification](../README.md)

How a fetch checks one element of a page for one declared transition, for example from `Out of stock` to `In stock`. Read this page before you change `orchestrator/target_watch.py` or the watch models in `thorondor_contracts.py`. The request and result fields are listed by the [Agent interface](../agent-interface/README.md).

A `watch` names a target element, the `desired` state and, optionally, the `expected` state before it. The answer is `watch.condition_met`. It is `true` only when the target is found, its stored state matched the start of the transition, and its current state matches `desired`. Every doubtful case gives `false`.

A watch needs the [page cache](page-cache.md), because it compares with a stored state. For a request that bypasses the cache, the watch returns `resolution` `unsupported`. A watch is evaluated only when a caller sends it: Thorondor runs no schedule and sends no notification.

## Finding the target

The watch reads the raw HTML of the page, or its HTML when there is no raw HTML. The target is given in exactly one of three ways:

| Locator | Matches |
|---|---|
| `css` | One compound selector: tag, `#id`, `.class` and one `[attribute]` or `[attribute=value]`, without lists, combinators or pseudo-classes |
| `role`, with an optional `name` | The `role` attribute, or the implied role of links, buttons, headings, form fields and images. `name` is compared with `aria-label`, `alt`, `title`, `value` or the text, the first that is present |
| `text`, with a required `section` | The innermost element whose text contains the given text |

`section` limits any locator to elements inside a `section`, `article`, `main`, `aside` or `div` with that name. The name is its `aria-label`, `data-section` or `id`, or the text of a heading directly inside it. Texts are compared without case and with white space collapsed.

| `resolution` | Case |
|---|---|
| `found` | Exactly one element matches |
| `missing` | No element matches, or the page is a removal record |
| `ambiguous` | More than one element matches |
| `unsupported` | The outcome is neither `content` nor a removal record, the page has no HTML or is larger than the limits below, or the request bypassed the cache |

## Flow

1. The current state of the target is read: its text, and the attributes that `expected` and `desired` name. An absent attribute counts as an empty value.
2. The state is compared with the last stored `found` state of the same watch. `watch.state` is `new` without one, `same` when text and attributes are equal, else `changed`. A `missing` target with a stored state is `removed`.
3. `condition_met` is `true` when `watch.state` is `changed`, the stored state matches `expected`, and the current state matches `desired`. Without `expected`, the stored state must not match `desired`. `match` is `exact` or `contains`.
4. The new state is stored with the page. An unresolved target keeps the last `found` state as the baseline, so a passing failure does not hide a transition.

The first observation is `new` and never meets the condition. A met condition is reported to one request: every later check, and a concurrent request that reuses the same refresh, compares with the new state. A fetch that is not stored, such as a timeout, changes no stored state.

## Limits

- History belongs to the cache key and the complete watch definition. A different locator, `expected`, `desired` or `match` starts a new history, and so does a different capability list. It ends with the page's [retention](page-cache.md#retention).
- While the stored page is fresh and the watch has history, the stored state is returned without a fetch. Set `force_refresh` to check the live page.
- `stale_while_revalidate` has no effect on a watch.
- A page with more than 10,000 elements or 128 levels is `unsupported`. The text and each attribute value are cut to 1,024 characters, and only the first 32 attributes in alphabetical order are read.
- A `css` selector outside the supported form is refused or matches nothing.
- No script or regular expression from the caller is run.

## Decision

- [A watch fires only on the declared transition](../../adr/0232-a-watch-fires-only-on-the-declared-transition.md)
- [Watch targets are declarative](../../adr/0233-watch-targets-are-declarative.md)
- [A watch keeps its last found state](../../adr/0234-a-watch-keeps-its-last-found-state.md)
- [No schedules, notifications, webhooks or browser actions](../../adr/0623-no-schedules-notifications-webhooks-or-browser-actions.md)
