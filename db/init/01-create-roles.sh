#!/bin/bash
set -euo pipefail

: "${DIALIN_APP_PASSWORD:=app_local_only_change_me}"
: "${DIALIN_MIGRATOR_PASSWORD:=migrator_local_only_change_me}"

psql --set=ON_ERROR_STOP=1 \
  --username "$POSTGRES_USER" \
  --dbname "$POSTGRES_DB" \
  --set=app_password="$DIALIN_APP_PASSWORD" \
  --set=migrator_password="$DIALIN_MIGRATOR_PASSWORD" \
  --set=database_name="$POSTGRES_DB" \
  --file=/docker-entrypoint-initdb.d/02-create-roles.sql
