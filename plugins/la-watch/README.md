# Codex Watch

Use `$la-watch:watch` to wait in the background for a deadline, condition, or event. On a trigger, Watch queues a short message to the same Codex chat, requests continuation, and attempts a desktop notification. Trusted hooks cancel superseded waits and filter obsolete events. Saved conditions can be rearmed.

Watch requires stable Codex CLI 0.166.0+, Python 3.6+ with the standard library, trusted Watch hooks, and an existing systemd user manager on Ubuntu 18.04+ or launchd on macOS 14+. Automatic continuation uses the existing Codex daemon. State is local and expires automatically. Watch installs no boot or login automation.

- [Watch guide](https://github.com/pallgeuer/la-dev-codex-plugins/blob/main/docs/skills/codex_watch.md)
- [Installation](https://github.com/pallgeuer/la-dev-codex-plugins/blob/main/docs/plugins/installation.md)
- [Privacy](https://github.com/pallgeuer/la-dev-codex-plugins/blob/main/PRIVACY.md)
- [Terms](https://github.com/pallgeuer/la-dev-codex-plugins/blob/main/TERMS.md)
- [Security](https://github.com/pallgeuer/la-dev-codex-plugins/blob/main/SECURITY.md)
- [Support](https://github.com/pallgeuer/la-dev-codex-plugins/issues)
