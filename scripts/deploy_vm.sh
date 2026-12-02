#!/usr/bin/env bash
# Deploy a merged main commit to the clubops-prod VM, and roll back unless the new image is
# the one running, healthy, and /api/me answers 401. Run as root (sudo -i), one line:
#   curl -fsSLo /root/deploy.sh https://raw.githubusercontent.com/Nohra2005/ClubOps/main/scripts/deploy_vm.sh && bash /root/deploy.sh <SHA>
# Holds no secrets: the Google client id is read from the running container (F-529, D-275).
set -euo pipefail

SHA=${1:-}
[[ $SHA =~ ^[0-9a-f]{40}$ ]] || { echo "STOP: give the full 40-character merged commit SHA"; exit 2; }
TAG=${SHA:0:7}
REPO=${CLUBOPS_REPO:-Nohra2005/ClubOps}
P=${CLUBOPS_PROJECT:-clubops-prod}
C=${CLUBOPS_COMPOSE:-/opt/clubops/compose.yaml}
APP=${CLUBOPS_APP:-clubops-prod-app-1}
HOST=${CLUBOPS_HOST:-https://clubops-aub-chris.swedencentral.cloudapp.azure.com}
WAIT=${CLUBOPS_DEPLOY_WAIT:-5}
WORK=${CLUBOPS_WORK:-/tmp}/clubops-$TAG
IMAGE_LINE='("?image"?: *"?)clubops:[^"[:space:]]+'   # JSON (monitoring installer) or YAML, any tag

ON_MAIN=$(curl -fsS "https://api.github.com/repos/$REPO/compare/main...$SHA" | grep -o '"status": *"[a-z]*"' | head -1 || true)
[[ $ON_MAIN =~ \"(identical|behind)\" ]] || { echo "STOP: $SHA is not on main ($ON_MAIN)"; exit 2; }
OLD=$(docker inspect -f '{{.Config.Image}}' "$APP"); echo "live now: $OLD"
CID=$(docker exec "$APP" printenv CLUBOPS_WEB_GOOGLE_CLIENT_ID || true)
[ -n "$CID" ] || CID=$(docker history --no-trunc "$OLD" | grep -o 'VITE_GOOGLE_CLIENT_ID=[^ ]*' | head -1 | cut -d= -f2 || true)
[ -n "$CID" ] || { echo "STOP: no sign-in client id found"; exit 1; }
[ "$(grep -cE "$IMAGE_LINE" "$C")" = 1 ] || { echo "STOP: expected exactly one clubops image line in $C"; exit 1; }

echo "1/4 backing up the databases"
docker exec -i "$APP" python - <<'PY'
import os, sqlite3, time, pathlib
d = pathlib.Path(os.environ.get("CLUBOPS_DATA_DIR", "/var/data/clubops"))
b = d / "backups" / time.strftime("%Y%m%d-%H%M%S"); n = 0
for f in sorted(d.rglob("*.db")):
    if "backups" in f.parts: continue
    t = b / f.relative_to(d); t.parent.mkdir(parents=True, exist_ok=True)
    s, o = sqlite3.connect(f), sqlite3.connect(t); s.backup(o); o.close(); s.close(); n += 1
print("backed up", n, "databases to", b)
PY

echo "2/4 building clubops:$TAG"
rm -rf "$WORK" && mkdir -p "$WORK"
curl -fsSL "https://codeload.github.com/$REPO/tar.gz/$SHA" | tar -xz -C "$WORK" --strip-components=1
docker build -q --build-arg VITE_GOOGLE_CLIENT_ID="$CID" --label org.opencontainers.image.revision="$SHA" -t "clubops:$TAG" "$WORK"
rm -rf "$WORK"

echo "3/4 switching"
BAK=$C.bak-$(date +%Y%m%d-%H%M%S); cp "$C" "$BAK"
rollback() {
  trap - ERR
  echo "ROLLBACK: $1; restoring $BAK ($OLD)"
  cp "$BAK" "$C"; docker compose -p "$P" -f "$C" up -d --force-recreate app
  exit 1
}
trap 'rollback "a step failed"' ERR
sed -i -E "s#$IMAGE_LINE#\\1clubops:$TAG#" "$C"
grep -qE "clubops:$TAG([\"[:space:]]|\$)" "$C" || rollback "compose file still not on clubops:$TAG"
docker compose -p "$P" -f "$C" up -d --force-recreate app
RUN=$(docker inspect -f '{{.Config.Image}}' "$APP" 2>/dev/null || echo none)
[ "$RUN" = "clubops:$TAG" ] || rollback "the app runs $RUN, not clubops:$TAG"
H=none; for _ in $(seq 1 18); do sleep "$WAIT"; H=$(docker inspect -f '{{.State.Health.Status}}' "$APP" 2>/dev/null || echo none); [ "$H" = healthy ] && break; done
ME=$(curl -s -o /dev/null -w '%{http_code}' "$HOST/api/me" || echo 000)
[ "$H" = healthy ] && [ "$ME" = 401 ] || rollback "health=$H /api/me=$ME"
trap - ERR
echo "4/4 OK: clubops:$TAG running, health=$H, /api/me=$ME (401 expected). Rollback file: $BAK"
