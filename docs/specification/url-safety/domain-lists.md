# Domain lists
[URL safety](README.md) · [System specification](../README.md)

Which hosts the operator and the caller permit or block. This page owns the four lists, how an entry matches a host and where each list applies. Read it before you change `domain_lists` in `orchestrator/selection.py` or `_operator_domain_allows` in `orchestrator/pipeline_seams.py`.

| List | Set by | Effect |
|---|---|---|
| `DOMAIN_BLOCKLIST` | The operator | A host that matches an entry is refused |
| `DOMAIN_ALLOWLIST` | The operator | With `ALLOWLIST_ONLY=true`, a host that matches no entry is refused; with `false`, the list has no effect |
| `domains` | A search request | A host that matches no entry is refused for that search |
| `exclude_domains` | A search request | The entries join `DOMAIN_BLOCKLIST` for that search |

An entry matches its own host and every subdomain: `example.com` matches `www.example.com`. `canonical_host` in `orchestrator/normalize.py` prepares both sides: lower case, no trailing dot, the ASCII form of the name, and the standard form of an IP literal. The blocklist is applied before the allowlist, so a host on both lists is refused.

## Flow

1. **Search.** After the [address policy](address-policy.md), `domain_lists` builds the two sets for the request. Discovery counts only the URLs that they permit when it decides whether it found [enough](../search/discovery-and-engines.md#flow), and `SelectionPolicyImpl` refuses each URL that they exclude. `stats.url_diagnostics` names the reason: `invalid_host`, `blocked_domain` or `outside_allowlist`.
2. **Fetch, map and crawl.** `crawl_url_safety` calls `_operator_domain_allows` before the address rule. A refusal has the same outcome as a blocked address.
3. **Machine-readable address.** The operator's lists apply to the host of a [machine-readable address](../page-fetch/crawl4ai-client.md#machine-readable-addresses), `api.stackexchange.com` or `api.github.com`. When they refuse it, the normal page is read. `domains` and `exclude_domains` apply only to the normal address.
4. **Result page of the browser backup.** No list applies to the [result page](../search/browser-backup.md#flow) of DuckDuckGo. Its results pass the lists like those of every source, as in step 1.
5. **Final URL.** The [final-URL check](final-url-check.md) applies the operator's lists to a final URL that differs from the requested one.

## Caller and operator allowlists together

With `ALLOWLIST_ONLY=true`, a search uses the intersection of `domains` and `DOMAIN_ALLOWLIST`, so a caller can narrow the operator's list and cannot widen it.

The intersection compares the entries as text, before any subdomain matching. Operator entries are lower case after loading. With `DOMAIN_ALLOWLIST=example.com`, the request entry `example.com` selects the host and its subdomains, while `docs.example.com` or `Example.com` selects nothing, and the search ends with the reason `no_urls_after_selection`.

## Limits

- An empty `DOMAIN_ALLOWLIST` with `ALLOWLIST_ONLY=true` permits no host.
- With `ALLOWLIST_ONLY=false`, every host that passes the address policy and is not on the blocklist is accepted. An operator who wants a closed set of sites sets `ALLOWLIST_ONLY=true` and fills `DOMAIN_ALLOWLIST`.
- With `ALLOWLIST_ONLY=true`, the entry `github.com` also permits `api.github.com`, while a Stack Exchange site needs `stackexchange.com` or `api.stackexchange.com` beside its own entry to be read at its API. `api.stackexchange.com` on `DOMAIN_BLOCKLIST` turns that way of reading off, and `api.github.com` does the same for READMEs.
- `domains` and `exclude_domains` exist only for a search. Fetch, map and crawl follow the operator's lists.
- [Deployment](../deployment/README.md) owns the defaults of the three variables, and the [Agent interface](../agent-interface/README.md) owns the request fields.

## Decision

- [Match a domain entry with the host and its subdomains](../../adr/0505-match-domain-entries-with-subdomains.md)
- [Intersect the caller's domains with the operator's allowlist](../../adr/0506-intersect-caller-domains-with-the-operator-allowlist.md)
