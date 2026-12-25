#!/bin/sh
# Use a selected native KDE prompt and an existing agent.
set -eu

if [ "$#" -lt 4 ]; then
    printf '%s\n' 'Usage: kde-load-ssh-keys.sh SSH_ADD KDE_ASKPASS FALLBACK_SOCKET KEY [KEY ...]' >&2
    exit 2
fi
ssh_add=$1
SSH_ASKPASS=$2
SSH_AUTH_SOCK=${SSH_AUTH_SOCK:-$3}
SSH_ASKPASS_REQUIRE=force
shift 3

for path in "$ssh_add" "$SSH_ASKPASS" "$SSH_AUTH_SOCK" "$@"; do
    case "$path" in
        /*) ;;
        *) printf '%s\n' 'Use absolute executable, socket and key paths.' >&2; exit 2 ;;
    esac
done
if [ ! -x "$ssh_add" ] || [ ! -x "$SSH_ASKPASS" ] || [ ! -S "$SSH_AUTH_SOCK" ]; then
    printf '%s\n' 'The selected OpenSSH client, KDE prompt or existing agent is unavailable.' >&2
    exit 1
fi
for key do
    if [ ! -f "$key" ]; then
        printf '%s\n' 'A selected SSH key file is unavailable.' >&2
        exit 1
    fi
done
export SSH_ASKPASS SSH_AUTH_SOCK SSH_ASKPASS_REQUIRE
exec "$ssh_add" "$@" </dev/null
