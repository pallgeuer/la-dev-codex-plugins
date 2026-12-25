#!/bin/bash
# Confirm the current KDE session is locked before putting displays in standby.
set -eu

fail() {
    printf 'Lock and turn off screens: %s\n' "$1" >&2
    if [[ -n "${WAYLAND_DISPLAY:-}${DISPLAY:-}" ]] && command -v kdialog >/dev/null 2>&1 && command -v timeout >/dev/null; then
        timeout -k 2 60 kdialog --title 'Lock and turn off screens' --error "$1" </dev/null >/dev/null 2>&1 &
    fi
    exit 1
}

[[ $# == 0 ]] || fail 'This command accepts no arguments.'
command -v timeout >/dev/null || fail 'GNU timeout is unavailable.'

case "${XDG_SESSION_TYPE:-}" in
    wayland)
        command -v kscreen-doctor >/dev/null || fail 'kscreen-doctor is unavailable.'
        screen_off=(kscreen-doctor --dpms off)
        ;;
    x11)
        command -v xset >/dev/null || fail 'xset is unavailable.'
        screen_off=(xset dpms force off)
        ;;
    *) fail 'Run this command within a Wayland or X11 KDE desktop session.' ;;
esac

if command -v qdbus6 >/dev/null 2>&1; then
    dbus=(qdbus6)
elif command -v qdbus >/dev/null 2>&1; then
    dbus=(qdbus)
else
    fail 'Neither qdbus6 nor qdbus is available.'
fi

dbus=(timeout --kill-after=1s 2s "${dbus[@]}" org.freedesktop.ScreenSaver /ScreenSaver)
"${dbus[@]}" org.freedesktop.ScreenSaver.Lock || fail 'KDE could not lock the session. Screens were left on.'

# Allow the launch key or click to settle before attempting standby.
sleep 1
for ((attempt = 0; attempt < 20; attempt++)); do
    locked=$("${dbus[@]}" org.freedesktop.ScreenSaver.GetActive) || fail 'Could not confirm the lock. Screens were left on.'
    if [[ "$locked" == true ]]; then
        timeout --kill-after=1s 10s "${screen_off[@]}" || fail 'The session locked, but display standby failed.'
        exit 0
    fi
    sleep 0.1
done
fail 'KDE did not confirm the lock. Screens were left on.'
