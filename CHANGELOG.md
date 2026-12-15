# Changelog

## 1.2.0 — 2026-12-15

* New: **Open terminal here** (NVDA+Control+Shift+T, works anywhere). Uses the folder open in File Explorer (including Windows 11 tabs), the desktop, or the current folder of a local cmd / PowerShell / Git Bash; otherwise the last Explorer folder or your home folder.
* Programs found automatically: Command Prompt, Windows PowerShell, PowerShell 7, Windows Terminal and every visible profile, Git Bash, MSYS2 (UCRT64, MINGW64, MSYS, CLANG64), Cygwin, each WSL distribution, Nushell, PuTTY and KiTTY (open the program or connect to a saved session), Cmder, ConEmu, Tabby, WezTerm, Alacritty, Visual Studio Developer Command Prompt and Developer PowerShell, VS Code, plus your own programs with `{dir}` in the arguments.
* Git Bash, MSYS2, Cygwin, WSL and Nushell open inside Windows Terminal by default when it is installed (best NVDA reading); a checkbox switches per launch.
* Run as administrator (UAC), keeping the folder even for cmd and PowerShell, which otherwise start in System32 when elevated.
* Always opens in the folder that is open in File Explorer. Keyboard users always have the item under the cursor selected, so that folder is only offered as a checkbox in the dialog ("Open in the selected folder instead"); a setting can make it checked by default.
* Programs NVDA can read only a little (WezTerm, Alacritty, Tabby) are hidden unless enabled in settings.
* Direct commands without the dialog (no default keys; assign in Input gestures): last used terminal, Command Prompt, Windows PowerShell, PowerShell 7, Windows Terminal, Git Bash, WSL, PuTTY.
* Programs are detected in the background at start, so the dialog opens immediately.
* API check tool reads NVDA sources written for newer Python versions (NVDA's development branch targets Python 3.15).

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
