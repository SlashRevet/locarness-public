# locarness/sandbox:1 — the sandbox every model command runs in (MCP-6, D-024): python 3.12, node, a C toolchain, graphify, the
# MCP shell server; reconstructed 2026-10-12 (D-108) from the image's own history (the image was built 2026-09-27 without a
# checked-in recipe). Build: docker build -f sandbox/Dockerfile -t locarness/sandbox:1 sandbox/
FROM python:3.12
RUN apt-get update \
 && apt-get install -y --no-install-recommends git curl ca-certificates ripgrep nodejs npm build-essential \
 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir "mcp==1.*"
RUN pip install --no-cache-dir "graphifyy==0.9.20"
COPY sandbox_mcp.py /opt/sandbox_mcp.py
WORKDIR /workspace
ENTRYPOINT ["python", "-u", "/opt/sandbox_mcp.py"]
