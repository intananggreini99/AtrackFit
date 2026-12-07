#!/bin/bash
# Dijalankan sekali oleh image Postgres saat volume data masih kosong.
# Membuat dua database di server yang sama: "atrackfit" (data sistem) dan "airflow" (metadata Airflow),
# memasang PostGIS dan TimescaleDB, lalu membuat tabel AtrackFit dengan pemilik pengguna atrackfit.
set -euo pipefail
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres <<SQL
CREATE USER ${ATRACKFIT_DB_USER} WITH PASSWORD '${ATRACKFIT_DB_PASSWORD}';
CREATE DATABASE atrackfit OWNER ${ATRACKFIT_DB_USER};
CREATE USER ${AIRFLOW_DB_USER} WITH PASSWORD '${AIRFLOW_DB_PASSWORD}';
CREATE DATABASE airflow OWNER ${AIRFLOW_DB_USER};
SQL
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname atrackfit <<SQL
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS timescaledb;
SQL
# SET ROLE: tabel dimiliki atrackfit (Airflow, API, dan ingest masuk sebagai atrackfit)
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname atrackfit \
  -c "SET ROLE ${ATRACKFIT_DB_USER}" -f /docker-entrypoint-initdb.d/sql/skema.sql
