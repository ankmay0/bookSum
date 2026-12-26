#!/bin/sh
# Puts a backup back. Everything added since is lost. Usage: scripts/restore.sh backups/<time>
set -eu
cd "$(dirname "$0")/.."
from="${1:?which backup?}"
for file in booksum.dump keycloak.dump storage.tar; do [ -s "$from/$file" ] || { echo "$from/$file is missing"; exit 1; }; done
docker compose stop app worker beat keycloak storage
docker compose up -d --wait postgres
for name in booksum keycloak; do
  docker compose exec -T postgres dropdb -U postgres --force --if-exists "$name" < /dev/null
  docker compose exec -T postgres createdb -U postgres -O "$name" "$name" < /dev/null
  docker compose exec -T postgres pg_restore -U postgres --exit-on-error -d "$name" < "$from/$name.dump"
done
docker run --rm -i -v booksum_storage:/data postgres:17 sh -c 'find /data -mindepth 1 -delete && tar -C /data -xf -' < "$from/storage.tar"
# the worker builds the search index again from these events
docker compose exec -T postgres psql -U postgres -q booksum < /dev/null -c "
  INSERT INTO outbox_events (id, kind, book_id, status, attempts)
  SELECT gen_random_uuid(), kind, books.id, 'waiting', 0 FROM books, unnest(ARRAY['index_summaries', 'index_passages']) AS kind"
docker compose up -d --wait
echo "Restored $from. Search by meaning is complete again in a few minutes."
