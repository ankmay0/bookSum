#!/bin/sh
# Writes .env with random passwords. Usage: scripts/make_env.sh [public address] [sign-in address]
set -eu
cd "$(dirname "$0")/.."
[ ! -e .env ] || { echo ".env is already there"; exit 1; }
umask 077
random() { openssl rand -hex 24; }
cat > .env <<END
ENVIRONMENT=local
PUBLIC_URL=${1:-http://localhost:7861}
KEYCLOAK_PUBLIC_URL=${2:-http://localhost:7870}
READER_ID=$(uuidgen | tr 'A-Z' 'a-z')
READER_NAME=reader
READER_PASSWORD=$(random)
POSTGRES_PASSWORD=$(random)
BOOKSUM_DB_PASSWORD=$(random)
KEYCLOAK_DB_PASSWORD=$(random)
KEYCLOAK_ADMIN_PASSWORD=$(random)
KEYCLOAK_CLIENT_SECRET=$(random)
S3_ACCESS_KEY=$(random)
S3_SECRET_KEY=$(random)
END
echo "Wrote .env. The first reader's name and password are in it."
