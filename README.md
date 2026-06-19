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

## Requirements

- Linux with the `openvpn3-linux` package installed and its D-Bus services
  running (`net.openvpn.v3.*`)
- System packages: `python3-gi`, `python3-dbus`
- Python 3 with PySide6 (see `requirements.txt`)

This app talks to the system D-Bus services via the official `openvpn3`
Python bindings, so it relies on system-installed `gi`/`dbus` packages
rather than ones installed in the virtualenv. The provided `myenv` is set up
with `include-system-site-packages = true` for this reason.

## Running

```bash
./openvpn3-gui.sh
```

or directly:

```bash
./myenv/bin/python main.py
```

## Desktop integration

A `.desktop` launcher pointing at `openvpn3-gui.sh` can be placed in
`~/.local/share/applications/` to run the app from the Linux Mint menu like
any other application.
