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
  A ZSH/BASH terminal emulation addon for the kshell overlay.
</p>
<p align="center">
    <img src="https://img.shields.io/badge/python-3.12+-blue?style=flat-square" alt="Python">
    <img src="https://img.shields.io/badge/platform-macOS-lightgrey?style=flat-square" alt="Platform">
</p>

⠀

## What is kterminal?

`kterminal` is a lightweight, drop-in pseudo-terminal emulator that mounts directly into your `kshell` dashboard. It provides instant access to your local shell (`zsh` or `bash`) via a global hotkey, without having to wait for bloated Electron-based terminal apps to launch.

### Core Features
* **Native PTY Integration**: Spawns a pseudo-terminal natively attached to your default macOS shell environments.
* **VT100 Emulation**: Accurately renders ANSI escape sequences and terminal colors using the `pyte` library.
* **60FPS Rendering**: Uses a 16ms debounced rendering loop to ensure the `kshell` UI never freezes, even when running high-output commands like `npm install`.

⠀

## Screenshots section

<img src="kterminal.png" alt="Screenshot" width="600">

⠀

## How to Use (For Users)

1. Make sure you have the **kshell** plugin installed and enabled in `ktools` first, as `kterminal` mounts directly into its interface.
2. Download the `kterminal` `.zip` archive from the Releases page.
3. Open the **ktools Plugin Manager** from your menu bar and click **import plugins** to install it.
4. Hit `Cmd + Space` to open `kshell` and navigate to the `kterminal` tab. Start typing your commands!

⠀

by kriaiss.
