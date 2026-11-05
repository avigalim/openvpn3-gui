# OpenVPN 3 GUI

A simple desktop GUI for managing OpenVPN 3 connections on Linux.

## Why this exists

OpenVPN Connect's official Linux client is CLI-only, and the OpenVPN
connection manager that ships on Linux Mint 22.3 didn't work properly on my
setup. I went looking for an existing GUI front-end for OpenVPN 3 and
couldn't find one that fit, so I built this one instead.

It's a small PySide6 application that talks directly to the `openvpn3-linux`
D-Bus services to import configuration profiles and start/stop VPN sessions,
with a system tray icon for quick connect/disconnect.

## Features

- Import, list, and remove OpenVPN 3 configuration profiles
- Connect/disconnect with live status (including server name/IP once
  connected)
- Prompts for username/password (or other credentials) when a profile
  requires them
- System tray icon with quick Connect/Disconnect/Quit, independent of the
  main window

## Tested on

Linux Mint 22.3 (Cinnamon). It hasn't been tried on other distros or
desktop environments — it should work anywhere `openvpn3-linux` and PySide6
run, but that's untested.

## Requirements

System packages (Debian/Ubuntu/Mint package names):

- `openvpn3-client` — the `openvpn3-linux` D-Bus services
  (`net.openvpn.v3.*`) and the `openvpn3` Python bindings this app calls into
- `python3-gi` — GLib main loop integration
- `python3-dbus` — D-Bus bindings used by the `openvpn3` Python module

```bash
sudo apt install openvpn3-client python3-gi python3-dbus
```

Python packages (installed via `requirements.txt`):

- `PySide6`

`gi`, `dbus`, and `openvpn3` are **not** pip-installable in any meaningful
way here — they come from the system packages above. The app's virtualenv
must therefore be created with `--system-site-packages` so it can see them.

## Setup

```bash
git clone <this-repo-url>
cd openvpn3-gui
python3 -m venv --system-site-packages myenv
./myenv/bin/pip install -r requirements.txt
```

## Running

```bash
./openvpn3-gui.sh
```

or directly:

```bash
./myenv/bin/python main.py
```

## Desktop integration

To add OpenVPN 3 to your application menu (the start button), run this once
from the project folder, after the Setup steps:

```bash
./install-shortcut.sh
```

It creates `~/.local/share/applications/openvpn3-gui.desktop` pointing at
this folder, so don't move or delete the folder afterwards. If you do move
it, run the script again. To remove the entry:

```bash
./install-shortcut.sh --remove
```

## License

MIT — see [LICENSE](LICENSE).
