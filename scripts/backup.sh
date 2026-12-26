#!/bin/sh
# Saves the databases and the stored files to backups/<time>/. Qdrant is left out: restore.sh builds it again.
# Keep a copy of .env in a safe place too. It is not part of the backup.
set -eu
cd "$(dirname "$0")/.."
umask 077
to="backups/$(date +%Y%m%d-%H%M%S)"
mkdir -p "$to"
for name in booksum keycloak; do
  docker compose exec -T postgres pg_dump -U postgres -Fc "$name" > "$to/$name.dump" < /dev/null
done
trap 'docker compose unpause storage' EXIT  # still for a moment, so that the copy is whole
docker compose pause storage
docker run --rm -v booksum_storage:/data:ro postgres:17 tar -C /data -cf - . > "$to/storage.tar" < /dev/null
echo "Saved $to"
