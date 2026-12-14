#!/usr/bin/env bash
# Start/stop the local HydraDB node (local-filesystem store, no MinIO). Usage: scripts/db.sh up|down|status
set -euo pipefail
cd "$(dirname "$0")/.."
IMG=ghcr.io/hydra-db/hydradb:0.5.0
case "${1:-status}" in
  up)
    mkdir -p .hydradb/store
    [ -f .hydradb/auth-token ] || { openssl rand -hex 24 > .hydradb/auth-token; chmod 600 .hydradb/auth-token; }
    # a container left by another checkout would serve that checkout's graph: replace it
    SRC=$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Source}}{{end}}{{end}}' hydradb 2>/dev/null || true)
    if [ -n "$SRC" ] && [ "$SRC" != "$PWD/.hydradb/store" ]; then docker rm -f hydradb >/dev/null; fi
    docker inspect hydradb >/dev/null 2>&1 && docker start hydradb >/dev/null || docker run -d --name hydradb \
      -p 127.0.0.1:7687:7687 -p 127.0.0.1:8443:8443 -p 127.0.0.1:9090:9090 \
      -v "$PWD/.hydradb/store:/data" -v "$PWD/.hydradb/auth-token:/run/secrets/auth-token:ro" \
      -e CLOUD_PROVIDER=local -e LOCAL_PATH=/data -e GRAPH_NAMESPACE=default -e GRAPH_ID=default \
      -e GRAPH_CELL_ID=cell-0 -e GRAPH_CELLS=cell-0 -e GRAPH_NODE_ID=node-0 \
      -e GRAPH_ADVERTISED_BOLT_ADDR=127.0.0.1:7687 -e GRAPH_BOLT_NODE_ADDRESSES=node-0=127.0.0.1:7687 \
      -e GRAPH_AUTH_TOKEN_FILE=/run/secrets/auth-token -e GRAPH_ALLOW_PLAINTEXT=true "$IMG" >/dev/null
    for _ in $(seq 1 60); do curl -fsS http://127.0.0.1:9090/readyz >/dev/null 2>&1 && { echo READY; exit 0; }; sleep 1; done
    docker logs --tail 30 hydradb; exit 1 ;;
  down) docker stop hydradb >/dev/null 2>&1 || true; echo stopped ;;
  status) docker stats --no-stream --format '{{.Name}} {{.MemUsage}}' hydradb 2>/dev/null || echo "not running" ;;
esac
