#!/bin/sh
# Read-only PostgreSQL host inventory for Gentoo/OpenRC installations.
# Run as root. SQL is executed as the local postgres OS account via peer auth.
set -eu

if [ "$(id -u)" -ne 0 ]; then
    echo "ERROR: run this inventory as root." >&2
    exit 2
fi

if ! id postgres >/dev/null 2>&1; then
    echo "ERROR: the postgres OS account does not exist." >&2
    exit 2
fi

printf '%s\n' '=== HOST ==='
printf 'hostname: '
hostname
printf 'kernel: '
uname -sr
printf 'postgres OS account: '
id postgres

printf '%s\n' '' '=== OPENRC SERVICE ==='
OPENRC_POSTGRESQL_SERVICE=${AUTODOC_POSTGRESQL_OPENRC_SERVICE:-postgresql-18}
if command -v rc-service >/dev/null 2>&1; then
    printf 'service: %s\n' "$OPENRC_POSTGRESQL_SERVICE"
    if rc-service "$OPENRC_POSTGRESQL_SERVICE" status; then
        :
    else
        status=$?
        printf 'rc-service %s status returned %s\n' "$OPENRC_POSTGRESQL_SERVICE" "$status"
    fi
else
    echo 'rc-service: unavailable'
fi

printf '%s\n' '' '=== POSTGRESQL CLIENT / BUILD ==='
if command -v pg_config >/dev/null 2>&1; then
    pg_config --version
    printf 'bindir: '
    pg_config --bindir
    printf 'sharedir: '
    pg_config --sharedir
else
    echo 'pg_config: unavailable in root PATH'
fi
if su - postgres -s /bin/sh -c 'command -v psql >/dev/null 2>&1'; then
    echo 'psql: available in postgres login environment'
else
    echo 'psql: unavailable in postgres login environment (SQL inventory cannot run)'
    exit 3
fi

APPLICATION_DATABASE=${AUTODOC_POSTGRESQL_DATABASE:-autodoc}
case "$APPLICATION_DATABASE" in
    ""|*[!a-zA-Z0-9_-]*)
        echo "ERROR: AUTODOC_POSTGRESQL_DATABASE must be a simple database name." >&2
        exit 2
        ;;
esac

printf '%s\n' '' '=== SERVER AND APPLICATION DATABASE INVENTORY (read-only SQL) ==='
printf 'application database: %s\n' "$APPLICATION_DATABASE"
# The login shell of the postgres account supplies its normal Gentoo PATH and
# peer-authenticated local socket environment. The selected database is the
# application database so schema/table/column inventory is not taken from the
# administrative postgres database. No password or config is changed.
su - postgres -s /bin/sh -c "exec psql -X -P pager=off -v ON_ERROR_STOP=1 --dbname='$APPLICATION_DATABASE'" <<'SQL'
\echo
\echo '--- SERVER IDENTITY AND ACTIVE SETTINGS ---'
SELECT name, setting, unit, source
FROM pg_settings
WHERE name IN (
    'server_version', 'server_version_num', 'data_directory',
    'config_file', 'hba_file', 'port', 'listen_addresses',
    'unix_socket_directories', 'unix_socket_permissions',
    'ssl', 'password_encryption', 'max_connections'
)
ORDER BY name;

\echo
\echo '--- CURRENT CONNECTION ---'
SELECT current_user, current_database(), inet_server_addr(),
       inet_server_port(), pg_postmaster_start_time();

\echo
\echo '--- ROLES (NO PASSWORD HASHES) ---'
SELECT rolname, rolsuper, rolcreatedb, rolcreaterole, rolcanlogin,
       rolinherit, rolreplication, rolconnlimit, rolvaliduntil
FROM pg_roles
ORDER BY rolname;

\echo
\echo '--- DATABASES ---'
SELECT datname, pg_get_userbyid(datdba) AS owner, pg_encoding_to_char(encoding) AS encoding,
       datcollate, datctype, datallowconn, datconnlimit, datistemplate
FROM pg_database
ORDER BY datname;

\echo
\echo '--- SCHEMAS ---'
SELECT n.nspname AS schema_name, pg_get_userbyid(n.nspowner) AS owner
FROM pg_namespace n
WHERE n.nspname NOT LIKE 'pg_%' AND n.nspname <> 'information_schema'
ORDER BY n.nspname;

\echo
\echo '--- USER TABLES AND SIZES ---'
SELECT schemaname, tablename, tableowner,
       pg_size_pretty(pg_total_relation_size(format('%I.%I', schemaname, tablename)::regclass)) AS total_size
FROM pg_tables
WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
ORDER BY schemaname, tablename;

\echo
\echo '--- USER TABLE COLUMNS ---'
SELECT table_schema, table_name, ordinal_position, column_name,
       data_type, udt_name, is_nullable, column_default
FROM information_schema.columns
WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY table_schema, table_name, ordinal_position;

\echo
\echo '--- INSTALLED EXTENSIONS ---'
SELECT e.extname, e.extversion, n.nspname AS schema_name
FROM pg_extension e
JOIN pg_namespace n ON n.oid = e.extnamespace
ORDER BY e.extname;

\echo
\echo '--- EFFECTIVE pg_hba RULE PARSING (NO FILE CONTENTS OR SECRETS) ---'
SELECT rule_number, file_name, line_number, type, database, user_name,
       address, netmask, auth_method, error
FROM pg_hba_file_rules
ORDER BY rule_number;

\echo
\echo '--- ACTIVE CONNECTION SUMMARY ---'
SELECT datname, usename, application_name, client_addr, state, count(*) AS connections
FROM pg_stat_activity
GROUP BY datname, usename, application_name, client_addr, state
ORDER BY datname, usename, application_name, state;
SQL

printf '%s\n' '' '=== END: no configuration, role, database, schema, or table was modified ==='
