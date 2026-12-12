# Changelog

## 1.1.0 — 2026-12-12

* Event-driven: the screen is checked when NVDA reports a text change in the focused terminal (`event_textChange`), batched over 120 ms, instead of every 400 ms. The timer is now only a backup (default 1 s) for background terminals, server lookups and terminals without events.
* Password prompts: typed characters are held back in `event_typedCharacter`; NVDA's keyboard settings are no longer modified (they are now `TypingEcho` values, and changing them could be saved into a profile).
* Questions (high-risk commands, install offer, delete, settings errors) use NVDA's `gui.message.MessageDialog`, with Cancel focused for risky actions.
* Windows calls use NVDA's typed `winBindings.user32` bindings (64-bit safe), with a ctypes fallback.
* Key names in "Keys that clear the command line" are validated when saving settings.
* New `tools/check_nvda_api.py` and a weekly GitHub workflow that checks every NVDA API the add-on uses against the latest stable NVDA and NVDA's development branch.
* Git Bash and other two-line prompts (zsh, Starship): the input line starting with a bare `$` or `❯` is recognized, so editing a command (E) no longer includes `$`, the finished sound works, and the `user@host MINGW64` header line and the empty line above it are skipped when reading lines and output.
* Tested with NVDA 2026.3.2; all NVDA APIs used are present in 2026.1 and in the current development code (2027.2).

## 1.0.1 — 2026-11-11

* Fixed: the add-on failed to start with `KeyError: 'termAssist'` when NVDA's configuration had no TermAssist section yet (for example after a fresh install or a configuration reset). The configuration section is now registered before anything reads it.
* Added a regression test that mimics NVDA's configuration cache.

## 1.0.0 — 2026-11-10

First public release.

* Terminal support: PuTTY family (incl. MTPuTTY/SuperPuTTY), Windows Terminal, Windows console; MobaXterm experimental.
* Command tracking: finished sound, error sound, background notification, last-command summary.
* Reading: lines 1–9 above the prompt, copy line, output viewer, history, top/bottom line, session info.
* Input: edit command line in a dialog, compose multi-line text, write files via heredoc (optional sudo/append).
* Password prompts mute typed-character echo.
* Full-screen profiles: nano, vim, less/man, top, htop.
* Command library: 163 core commands, 13 service packs, Thai/English search, parameters, values picked from the server, reasons for empty lists, high-risk confirmation, favorites, recent and custom commands, automatic service detection with install offer.
* Thai and English interface with a language setting; gettext template for other languages.
