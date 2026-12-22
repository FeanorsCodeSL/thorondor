# A document ID hashes the final URL and the full cleaned Markdown

A citation has to name the version of the page it quotes. `document_id` is therefore a hash of the final URL and the digest of the whole cleaned Markdown. The cleaner version, the fetch time, the status and the content type are not part of the hash, because with them the ID would change on every fetch of an unchanged page. A hash of a prefix of the text was rejected, because it does not identify the document.

Governs [Search](../specification/search/README.md), [Evidence identity](../specification/search/evidence-identity.md), `orchestrator/url_identity.py` and `orchestrator/clients/chunker_client.py`.
