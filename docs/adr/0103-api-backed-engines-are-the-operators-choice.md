# API-backed engines are the operator's choice

SearXNG's stock engines read the result pages of public search engines, which limit the rate or ask for a CAPTCHA under the volume of an agent loop. An engine with an API key is reliable under that volume. The bundled configuration enables only engines without a key and leaves an API-backed engine to the operator, who adds it to `searxng/settings.yml`. SearXNG stays the single source of discovery either way, so the choice affects no later stage.

Governs [Search](../specification/search/README.md), [Discovery and engines](../specification/search/discovery-and-engines.md) and `searxng/settings.yml`.
