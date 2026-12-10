#!/bin/sh
# Preserve existing settings and passwords; fill only missing/empty passwords.
set -eu
cd "$(dirname "$0")/.."
umask 077
temporary=$(mktemp .env.tmp.XXXXXX)
trap 'rm -f "$temporary"' EXIT HUP INT TERM
admin_password=$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')
app_password=$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')
llm_password=$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')
input=.env
if [ ! -f "$input" ]; then input=.env.example; fi
awk -v admin="$admin_password" -v app="$app_password" -v llm="$llm_password" '
    /^POSTGRES_ADMIN_PASSWORD=/ {
        seen_admin = 1
        if ($0 == "POSTGRES_ADMIN_PASSWORD=") print "POSTGRES_ADMIN_PASSWORD=" admin
        else print
        next
    }
    /^POSTGRES_APP_PASSWORD=/ {
        seen_app = 1
        if ($0 == "POSTGRES_APP_PASSWORD=") print "POSTGRES_APP_PASSWORD=" app
        else print
        next
    }
    /^POSTGRES_LLM_PASSWORD=/ {
        seen_llm = 1
        if ($0 == "POSTGRES_LLM_PASSWORD=") print "POSTGRES_LLM_PASSWORD=" llm
        else print
        next
    }
    { print }
    END {
        if (!seen_admin) print "POSTGRES_ADMIN_PASSWORD=" admin
        if (!seen_app) print "POSTGRES_APP_PASSWORD=" app
        if (!seen_llm) print "POSTGRES_LLM_PASSWORD=" llm
    }
' "$input" > "$temporary"
mv "$temporary" .env
printf '%s\n' '.env ready. Existing settings/passwords preserved; passwords are not printed.'
