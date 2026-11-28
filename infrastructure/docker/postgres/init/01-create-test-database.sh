#!/bin/sh
# Creates the database used by the backend integration tests (TEST_DATABASE_URL).
set -e
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-SQL
  CREATE DATABASE ledgerlens_test OWNER "$POSTGRES_USER";
SQL
