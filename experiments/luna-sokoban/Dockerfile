ARG BASE_IMAGE=mcr.microsoft.com/playwright:v1.57.0-noble
FROM ${BASE_IMAGE}
ARG CODEX_VERSION=0.160.0
RUN apt-get update && apt-get install -y --no-install-recommends git python3 ca-certificates && rm -rf /var/lib/apt/lists/*
RUN npm install --global @openai/codex@${CODEX_VERSION} && npm install --prefix /opt/browser playwright@1.57.0
RUN git config --system user.name 'Benchmark builder' && git config --system user.email 'benchmark@localhost' && git config --system init.defaultBranch main
ENV NODE_PATH=/opt/browser/node_modules
WORKDIR /workspace
CMD ["sleep","infinity"]
