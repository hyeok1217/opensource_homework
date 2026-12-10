#!/usr/bin/env bash
set -e

MODE="$1"
IMAGE="$2"
SHA="$3"
docker network create dog-net 2>/dev/null || true
docker rm -f dog-classifier 2>/dev/null || true

make_nginx_conf() {
  local TARGET="$1"
  cat > /tmp/dog_nginx.conf <<NGINX
user nginx;
worker_processes auto;
pid /var/run/nginx.pid;
events { worker_connections 1024; }
http {
    client_max_body_size 20M;
    server {
        listen 80;
        location / {
            proxy_pass http://${TARGET}:8000;
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host \$host;
            proxy_set_header X-Real-IP \$remote_addr;
        }
    }
}
NGINX
}

if [ "$MODE" = "baseline" ]; then
  if docker ps --format '{{.Names}}' | grep -q '^dog-proxy$' && curl -sf -F "file=@sample_dog.jpg" http://127.0.0.1:8000/predict >/dev/null 2>&1; then
    exit 0
  fi
  for c in $(docker ps -q --filter "publish=8000"); do docker stop "$c" || true; done
  docker rm -f dog-blue dog-green dog-proxy 2>/dev/null || true
  docker run -d --name dog-blue --network dog-net -p 8001:8000 -e DEPLOY_VERSION="$SHA" "$IMAGE"
  for i in $(seq 1 90); do
    curl -sf http://127.0.0.1:8001/health >/dev/null && break
    sleep 1
  done
  curl -sf -F "file=@sample_dog.jpg" http://127.0.0.1:8001/predict >/dev/null
  make_nginx_conf "dog-blue"
  docker create --name dog-proxy --network dog-net -p 8000:80 nginx:alpine >/dev/null
  docker cp /tmp/dog_nginx.conf dog-proxy:/etc/nginx/nginx.conf
  docker start dog-proxy >/dev/null
  for i in $(seq 1 20); do
    curl -sf http://127.0.0.1:8000/health >/dev/null && break
    sleep 0.5
  done
  curl -sf -F "file=@sample_dog.jpg" http://127.0.0.1:8000/predict >/dev/null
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
for i in $(seq 1 90); do
  curl -sf "http://127.0.0.1:$NEXT_PORT/health" >/dev/null && break
  sleep 1
done
curl -sf -F "file=@sample_dog.jpg" "http://127.0.0.1:$NEXT_PORT/predict" >/dev/null

sleep 2
make_nginx_conf "$NEXT"
docker cp /tmp/dog_nginx.conf dog-proxy:/etc/nginx/nginx.conf
docker exec dog-proxy nginx -t
docker exec dog-proxy nginx -s reload
sleep 3
docker rm -f "$PREV" 2>/dev/null || true
sleep 25

echo "after" > deploy-evidence/phase.txt
for i in $(seq 1 20); do
  grep -q '"phase": "after"' deploy-evidence/records.jsonl 2>/dev/null && break
  sleep 0.5
done
