<div align="center">
    <pre>
    __    __                      .__              .__ 
    |  | _/  |_  ___________  ____ |__| ____ _____  |  | 
    |  |/ /   __\/ __ \_  __ \/     \|  |/    \\__  \ |  | 
    |    <  |  | \  ___/|  | \/  Y Y  \  |   |  \/ __ \|  |__
    |__|_ \ |__|  \___  >__|  |__|_|  /__|___|  (____  /____/
        \/           \/            \/        \/     \/       
    </pre>
</div>
<p align="center">
    On-demand ZSH terminal emulator tab for kshell.
</p>
<p align="center">
    <img src="https://img.shields.io/badge/python-3.9+-blue?style=flat-square" alt="Python">
    <img src="https://img.shields.io/badge/platform-macOS-lightgrey?style=flat-square" alt="Platform">
    <img src="https://img.shields.io/badge/ktools-2.0.0+-brightgreen?style=flat-square" alt="ktools">
</p>

⠀

## What is kterminal?
kterminal is a `kshell` tab plugin providing an interactive macOS `zsh` terminal with scrollback history, color support, and clipboard shortcuts.

## Screenshots section

<div align="center">
<table>
  <tr>
    <td align="center"><b>Light Mode</b><br><img src="kterminal_light.png" alt="Light Mode" width="420"></td>
    <td align="center"><b>Dark Mode</b><br><img src="kterminal_dark.png" alt="Dark Mode" width="420"></td>
  </tr>
</table>
</div>

## Features
- **On-Demand Shell Startup:** Starts `/bin/zsh` only when you open the terminal tab for the first time, keeping background resource usage at zero until needed.
- **Full-Color Output & Scrollback:** Renders ANSI colors, bold/italic styles, and up to 1,000 lines of scrollback history matched to macOS light and dark appearance.
- **Selection, Copy/Paste & Control Keys:** Supports mouse text selection, `Cmd + C` / `Cmd + V` (plus right-click `copy` / `paste`), `Ctrl + A..Z` sequences, arrow keys, `Home`, `End`, `PageUp`, `PageDown`, `Delete`, and `Esc`.

## How to Use (For Users)
1. Install `kshell` and `kshelladdon_kterminal` in your ktools `plugins` directory (ktools installs required dependencies automatically).
2. Open `kshell` (`Alt + Space` by default) and switch to the `terminal` tab.
3. Type commands normally, select text and press `Cmd + C` (or right-click -> `copy`) to copy output, and press `Cmd + V` (or right-click -> `paste`) to paste into the shell.

---

## For Developers

### 1. Architecture & Implementation
`kshelladdon_kterminal` implements `TerminalTab(QWidget)` backed by a non-blocking PTY and `pyte` terminal emulation:

- **Tab Registration & Lazy PTY:** `Plugin` schedules `QTimer.singleShot(200, self.register)`, retrying every `200 ms` until `ktools.plugins["kshell"].shell` is ready and calling `shell.register_tab("terminal", "terminal", self.widget)`. `TerminalTab` defers spawning a shell until `showEvent()` invokes `ensure_pty()`, which runs `pty.fork()` -> `/bin/zsh -i` (`TERM=xterm-256color`, `LANG=en_US.UTF-8`), enables `os.O_NONBLOCK`, sends initial `TIOCSWINSZ` (`24 x 80`), and connects `QSocketNotifier(self.master_fd, QSocketNotifier.Type.Read)` to `read_from_pty()`.
- **VT100 Emulation & Throttled HTML Rendering:** `read_from_pty()` reads up to `4096` bytes per signal, decodes UTF-8 incrementally (`codecs.getincrementaldecoder("utf-8")(errors="ignore")`), feeds `pyte.Stream(pyte.HistoryScreen(cols, rows, history=1000))`, and coalesces UI repaints through a `16 ms` single-shot `render_timer`. `update_display()` reads `AppleInterfaceStyle == "Dark"` from `AppKit.NSUserDefaults`, formats up to `1000` combined history + screen lines with span styling and inverted cursor cell, restores active text selection (`QTextCursor`), and preserves manual scroll offset unless `verticalScrollBar().value() >= maximum() - 25`.
- **Dynamic Window Size & Input Mapping:** `resizeEvent()` computes grid columns (`max(10, (width - 30) // char_width)`) and rows (`max(5, (height - 30) // char_height)`) using `Menlo` `13` metrics, updates `pyte.HistoryScreen.resize()`, and dispatches `termios.TIOCSWINSZ`. `handle_keys()` maps macOS `Cmd` (`ControlModifier`) `C`/`V` to clipboard copy/paste, macOS `Ctrl` (`MetaModifier`) `A..Z` (`65..90`) to control codes `bytes([key - 64])`, and special keys (`Return`, `Backspace`, `Delete`, `Tab`, arrows, `Home`, `End`, `PageUp`, `PageDown`, `Escape`, `Space`) to VT100 byte sequences.

### 2. Configuration, Dependencies & Hooks
- **Manifest (`inf.json`):**
  - `name`: `"kshelladdon kterminal"`
  - `ktools_version`: `"2.0.0"`
  - `dependencies`: `["pyte"]`
  - `preserve`: `[]`
- **Config File:** None; no state is saved to disk.
- **Plugin Hooks & Cleanup (`unload()`):** `get_actions()` returns `[]`; `update_theme()` calls `self.widget.update_display()`. `unload()` marks `_unloaded = True`, runs `TerminalTab.cleanup()` (disables and deletes `QSocketNotifier`, closes `master_fd`, sends `signal.SIGKILL` to `self.pid` followed by `os.waitpid(self.pid, os.WNOHANG)`), unregisters `"terminal"` from `kshell.shell`, and schedules `deleteLater()`.
