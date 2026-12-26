#!/bin/sh
# Runs once, when the database is new: bookSum and Keycloak each get their own database and their own login.
set -eu
make() {
    psql -v ON_ERROR_STOP=1 -v name="$1" -v password="$2" --username "$POSTGRES_USER" <<'SQL'
CREATE ROLE :"name" LOGIN PASSWORD :'password';
CREATE DATABASE :"name" OWNER :"name";
REVOKE CONNECT ON DATABASE :"name" FROM PUBLIC;
SQL
}
make booksum "$BOOKSUM_DB_PASSWORD"
make keycloak "$KEYCLOAK_DB_PASSWORD"
