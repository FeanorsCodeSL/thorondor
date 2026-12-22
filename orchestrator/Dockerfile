FROM python@sha256:7e3a6aca9d74f93cca21a91d86a8dad8c34749afd5b4a98ee481c9c47b9f5ed4

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY orchestrator/requirements.lock ./requirements.lock
RUN pip install --no-cache-dir -r requirements.lock \
    && useradd --create-home --uid 10001 --shell /usr/sbin/nologin appuser \
    && install -d -o appuser -g appuser /var/lib/thorondor
COPY --chown=appuser:appuser --chmod=0555 orchestrator/ ./orchestrator/
COPY --chown=appuser:appuser --chmod=0444 thorondor_contracts.py ./thorondor_contracts.py
COPY --chown=root:root --chmod=0444 thorondor_mcp.py ./thorondor_mcp.py
COPY --chown=root:root --chmod=0444 thorondor_cli/__init__.py thorondor_cli/mcp_proxy.py ./thorondor_cli/

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8080/health').status==200 else 1)"

USER appuser
CMD ["uvicorn", "orchestrator.app:app", "--host", "0.0.0.0", "--port", "8080"]
