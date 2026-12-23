# Resolve hosts in worker threads

The address policy needs a DNS lookup, and `socket.getaddrinfo` blocks its thread until the resolver answers. The orchestrator runs each check on a dedicated worker thread pool (`url-safety-dns`) and limits how many run at the same time, so that a slow DNS answer does not stop the event loop, which also serves `/health` and every other request. Resolving on the event loop is what this choice replaced.

Governs [URL safety](../specification/url-safety/README.md), [Address policy](../specification/url-safety/address-policy.md) and `orchestrator/url_safety.py`.
