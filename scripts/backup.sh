#!/bin/sh
# Writes a data-only SQL dump of the results table to stdout.
# Usage on node1: ./scripts/backup.sh > backup.sql
kubectl exec deploy/postgres -- sh -c \
  'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --data-only --table=analysis_results'
