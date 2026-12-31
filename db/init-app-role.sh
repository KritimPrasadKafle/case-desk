#!/bin/bash
# Runs once, when the PostgreSQL container first initialises its data directory.
#
# The application must not connect as the image's default superuser: superusers
# bypass row-level security, which is what keeps one consultancy's data away
# from another's. This creates an ordinary role that owns the databases.
set -euo pipefail

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres <<-EOSQL
    CREATE ROLE casedesk LOGIN PASSWORD '${APP_DB_PASSWORD}' NOSUPERUSER NOBYPASSRLS;
    CREATE DATABASE casedesk OWNER casedesk;
    CREATE DATABASE casedesk_test OWNER casedesk;
EOSQL
