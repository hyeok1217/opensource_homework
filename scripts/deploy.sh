#!/usr/bin/env bash
set -e

MODE="$1"
IMAGE="$2"
SHA="$3"
CONF_DIR="$HOME/dog-proxy"
mkdir -p "$CONF_DIR"
docker network create dog-net 2>/dev/null || true
docker rm -f dog-classifier 2>/dev/null || true

write_nginx() {
  local TARGET="$1"
  cat > "$CONF_DIR/default.conf" <<NGINX
server {
    listen 80;
    client_max_body_size 20M;
    location / {
        proxy_pass http://${TARGET}:8000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
    }
}
NGINX
}

if [ "$MODE" = "baseline" ]; then
  if ! curl -sf http://127.0.0.1:8000/health >/dev/null 2>&1; then
    docker rm -f dog-blue dog-green dog-proxy 2>/dev/null || true
    docker run -d --name dog-blue --network dog-net -p 8001:8000 -e DEPLOY_VERSION="baseline-initial" "$IMAGE"
    for i in $(seq 1 90); do
      curl -sf http://127.0.0.1:8001/health >/dev/null && break
      sleep 1
    done
    write_nginx "dog-blue"
    docker run -d --name dog-proxy --network dog-net -p 8000:80 -v "$CONF_DIR:/etc/nginx/conf.d" nginx:alpine
    for i in $(seq 1 30); do
      curl -sf http://127.0.0.1:8000/health >/dev/null && break
      sleep 1
    done
  fi
  exit 0
fi

echo "during" > deploy-evidence/phase.txt
if docker ps --format '{{.Names}}' | grep -q '^dog-blue$'; then
  PREV="dog-blue"; NEXT="dog-green"; NEXT_PORT=8002
else
  PREV="dog-green"; NEXT="dog-blue"; NEXT_PORT=8001
fi

docker rm -f "$NEXT" 2>/dev/null || true
docker run -d --name "$NEXT" --network dog-net -p "$NEXT_PORT:8000" -e DEPLOY_VERSION="$SHA" "$IMAGE"

HEALTHY=0
for i in $(seq 1 90); do
  if curl -sf "http://127.0.0.1:$NEXT_PORT/health" >/dev/null; then
    HEALTHY=1; break
  fi
  sleep 1
done
[ "$HEALTHY" -eq 1 ] || { docker logs "$NEXT" || true; exit 1; }

sleep 8
write_nginx "$NEXT"
docker exec dog-proxy nginx -s reload
sleep 3
docker rm -f "$PREV" 2>/dev/null || true
sleep 25

echo "after" > deploy-evidence/phase.txt
for i in $(seq 1 20); do
  grep -q '"phase": "after"' deploy-evidence/records.jsonl 2>/dev/null && break
  sleep 0.5
done
