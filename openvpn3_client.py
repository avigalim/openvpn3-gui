import threading

import dbus
import openvpn3
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib


class OpenVPN3Client:
    def __init__(self):
        DBusGMainLoop(set_as_default=True)
        self.bus = dbus.SystemBus()
        self.config_mgr = openvpn3.ConfigurationManager(self.bus)
        self.session_mgr = openvpn3.SessionManager(self.bus)

        self.loop = GLib.MainLoop()
        self.thread = threading.Thread(target=self.loop.run, daemon=True)
        self.thread.start()

    def list_profiles(self):
        """Returns a list of dicts: {"name": ..., "path": ...}"""
        return [
            {"name": cfg.GetConfigName(), "path": str(cfg.GetPath())}
            for cfg in self.config_mgr.FetchAvailableConfigs()
        ]

    def import_profile(self, name, config_text, persistent=True):
        """Imports a config profile, returns its D-Bus object path"""
        cfg = self.config_mgr.Import(name, config_text, False, persistent)
        return str(cfg.GetPath())

    def remove_profile(self, cfg_path):
        self.config_mgr.Retrieve(cfg_path).Remove()

    def connect_profile(self, cfg_path, credential_prompt=None):
        """
        Starts a new VPN session for the given configuration path, or resumes
        one already running for it (OpenVPN3 only allows one session per
        config at a time).
        credential_prompt(label, is_password) -> value is called for any
        user input the backend requires (e.g. username/password).
        Returns the D-Bus session object path.
        """
        cfg = self.config_mgr.Retrieve(cfg_path)
        existing = self.session_mgr.LookupConfigName(cfg.GetConfigName())
        session = self.session_mgr.Retrieve(existing[0]) if existing else self.session_mgr.NewTunnel(cfg)

        try:
            for _ in range(5):
                try:
                    session.Ready()
                    break
                except dbus.exceptions.DBusException:
                    if credential_prompt is None:
                        raise
                    for slot in session.FetchUserInputSlots():
                        slot.ProvideInput(credential_prompt(slot.GetLabel(), slot.GetInputMask()))
            else:
                raise RuntimeError("VPN backend did not become ready")

            session.Connect()
        except Exception:
            try:
                session.Disconnect()
            except dbus.exceptions.DBusException:
                pass
            raise

        return str(session.GetPath())

    def disconnect_connection(self, session_path):
        self.session_mgr.Retrieve(session_path).Disconnect()

    def get_connection_status(self, session_path):
        """Returns {"minor": StatusMinor name, "message": human-readable reason}"""
        status = self.session_mgr.Retrieve(session_path).GetStatus()
        return {"minor": status["minor"].name, "message": status["message"]}

    def get_connection_info(self, session_path):
        """
        Returns server details for an active session:
        {"name": session/server name, "ip": server IP, "proto": "udp"/"tcp", "port": int}
        """
        session = self.session_mgr.Retrieve(session_path)
        proto, server_ip, server_port = session.GetProperty("connected_to")
        session_name = str(session.GetProperty("session_name"))
        return {
            "name": session_name or str(session.GetProperty("config_name")),
            "ip": str(server_ip),
            "proto": str(proto),
            "port": int(server_port),
        }
