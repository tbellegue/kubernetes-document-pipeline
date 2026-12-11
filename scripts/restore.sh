#!/bin/sh
# Loads a dump made by backup.sh into a fresh database. The storage service
# creates the table on startup, so deploy first, then restore.
# Usage on node1: ./scripts/restore.sh < backup.sql
kubectl exec -i deploy/postgres -- sh -c \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1'
