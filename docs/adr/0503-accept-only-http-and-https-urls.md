# Accept only `http` and `https` URLs

A discovered URL can carry any scheme, and schemes such as `file` and `gopher` widen what a crawl request can reach beyond web pages. The orchestrator refuses every scheme other than `http` and `https`, and every URL without a host. A URL without a scheme is refused as well; completing it with `http://` was rejected.

Governs [URL safety](../specification/url-safety/README.md), [Address policy](../specification/url-safety/address-policy.md) and `orchestrator/url_safety.py`.
