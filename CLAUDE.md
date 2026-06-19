# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a Python GUI application for managing OpenVPN 3 connections, built with PySide6 for the UI and pydbus for D-Bus communication with the OpenVPN 3 service.

## Code Structure

- `main.py`: Entry point that initializes the application and main window
- `openvpn3_client.py`: Handles communication with the OpenVPN 3 D-Bus service
- `ui/main_window.py`: Contains the main window UI with connection status, profile list, and controls

## Key Components

The application uses a state machine approach for connection management with four states:
- DISCONNECTED
- CONNECTING
- CONNECTED
- ERROR

## Dependencies

- PySide6 (Qt GUI framework)
- pydbus (D-Bus communication)
- gi.repository (GLib integration for D-Bus event loop)

## How to Run

```bash
python main.py
```

The application requires the OpenVPN 3 service to be running on the system with D-Bus interface available.

## Development Notes

The application currently has hardcoded profile names in the UI (Work VPN, Home VPN, Lab VPN) and the connection logic is partially implemented. The D-Bus communication is functional but the state update handling could be improved to properly monitor connection state changes from the OpenVPN 3 service.