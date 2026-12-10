#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
docker compose run --rm --no-deps -T --entrypoint python db-init - < tests/test_postgres_privileges.py
