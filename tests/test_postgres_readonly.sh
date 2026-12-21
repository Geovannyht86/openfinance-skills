#!/bin/sh
# Applies docs/postgres-readonly.sql to a throwaway cluster and proves the role cannot write.
# Never touches an existing server: own data dir, own port, unix socket only.
set -eu
BIN=${PG_BIN:-/Library/PostgreSQL/18/bin}
[ -x "$BIN/initdb" ] || { echo "SKIP: no PostgreSQL binaries"; exit 0; }
D=$(mktemp -d); P=55432
trap '"$BIN/pg_ctl" -D "$D/data" -m immediate stop >/dev/null 2>&1 || true; rm -rf "$D"' EXIT
"$BIN/initdb" -D "$D/data" -U admin --auth=trust >/dev/null
"$BIN/pg_ctl" -D "$D/data" -o "-p $P -k $D -c listen_addresses=''" -l "$D/log" -w start >/dev/null
A() { "$BIN/psql" -h "$D" -p $P -U admin -X -q -v ON_ERROR_STOP=1 "$@"; }
R() { "$BIN/psql" -h "$D" -p $P -U ofs_readonly -d ledger -X -q -tA "$@"; }
A -d postgres -c "CREATE DATABASE ledger"
A -d ledger -c "CREATE TABLE entries(id int primary key, amount numeric(18,2)); INSERT INTO entries VALUES (1, 100.00), (2, -100.00)"
A -d ledger -v dbname=ledger -f "$(dirname "$0")/../docs/postgres-readonly.sql"
A -d ledger -c "CREATE TABLE later(x int)"   # created after setup: default privileges must cover it
fail=0
expect_ok()   { out=$(R -c "$1" 2>&1) && echo "ok   allowed: $1 -> $out" || { echo "FAIL should work: $1 -> $out"; fail=1; }; }
expect_deny() { out=$(R -c "$1" 2>&1) && { echo "FAIL not blocked: $1"; fail=1; } || echo "ok   blocked: $1 -> $(echo "$out" | head -1)"; }
expect_ok   "SELECT sum(amount) FROM entries"
expect_ok   "SELECT count(*) FROM later"
expect_deny "INSERT INTO entries VALUES (3, 1)"
expect_deny "BEGIN READ WRITE; INSERT INTO entries VALUES (3, 1); COMMIT"
expect_deny "BEGIN READ WRITE; UPDATE entries SET amount = 0; COMMIT"
expect_deny "BEGIN READ WRITE; DELETE FROM entries; COMMIT"
expect_deny "BEGIN READ WRITE; CREATE TABLE evil(x int); COMMIT"
expect_deny "BEGIN READ WRITE; TRUNCATE entries; COMMIT"
expect_deny "COPY entries TO PROGRAM 'id'"
expect_deny "SELECT pg_read_file('postgresql.conf')"
expect_deny "BEGIN READ WRITE; CREATE ROLE x; COMMIT"
expect_deny "BEGIN READ WRITE; ALTER ROLE ofs_readonly SUPERUSER; COMMIT"
expect_deny "BEGIN READ WRITE; GRANT INSERT ON entries TO ofs_readonly; INSERT INTO entries VALUES (4, 1); COMMIT"  # GRANT without grant option is a no-op warning
[ "$(A -d ledger -tA -c 'SELECT sum(amount) FROM entries')" = "0.00" ] || { echo "FAIL data changed"; fail=1; }
exit $fail
