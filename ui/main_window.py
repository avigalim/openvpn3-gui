import os

from PySide6.QtWidgets import (
    QSystemTrayIcon,
    QMenu,
)

from PySide6.QtGui import QAction, QIcon

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QLabel,
    QPushButton,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QHBoxLayout,
    QGroupBox,
    QStatusBar,
    QFileDialog,
    QInputDialog,
    QLineEdit,
    QMessageBox,
)
from PySide6.QtCore import Qt, QTimer, QElapsedTimer

CONNECT_TIMEOUT_MS = 60_000

STYLESHEET = """
QMainWindow, QWidget#central {
    background-color: #f4f5f7;
}

QLabel#title {
    font-size: 16px;
    font-weight: 600;
    color: #1f2937;
}

QLabel#subtitle {
    color: #6b7280;
}

QGroupBox {
    background-color: #ffffff;
    border: 1px solid #e2e4e9;
    border-radius: 10px;
    margin-top: 10px;
    padding: 14px;
    font-weight: 600;
    color: #374151;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
}

QLabel#statusLabel {
    font-size: 15px;
    font-weight: 700;
    padding-bottom: 4px;
}

QLabel#detailLabel {
    color: #6b7280;
    font-size: 12px;
}

QListWidget {
    background-color: #ffffff;
    border: 1px solid #e2e4e9;
    border-radius: 10px;
    padding: 4px;
    outline: none;
}

QListWidget::item {
    padding: 8px 10px;
    border-radius: 6px;
    color: #1f2937;
}

QListWidget::item:selected {
    background-color: #2563eb;
    color: #ffffff;
}

QListWidget::item:hover:!selected {
    background-color: #eef2ff;
}

QPushButton {
    background-color: #ffffff;
    border: 1px solid #d1d5db;
    border-radius: 8px;
    padding: 7px 14px;
    color: #374151;
}

QPushButton:hover {
    background-color: #f3f4f6;
    border-color: #9ca3af;
}

QPushButton:pressed {
    background-color: #e5e7eb;
}

QPushButton:disabled {
    color: #9ca3af;
    background-color: #f3f4f6;
}

QPushButton#primaryButton {
    background-color: #2563eb;
    border: 1px solid #2563eb;
    color: #ffffff;
    font-weight: 600;
    font-size: 13px;
}

QPushButton#primaryButton:hover {
    background-color: #1d4ed8;
}

QPushButton#primaryButton:pressed {
    background-color: #1e40af;
}

QPushButton#primaryButton:disabled {
    background-color: #93c5fd;
    border-color: #93c5fd;
    color: #eff6ff;
}

QPushButton#dangerButton:hover {
    background-color: #fef2f2;
    border-color: #fca5a5;
    color: #b91c1c;
}

QStatusBar {
    background-color: #f4f5f7;
    color: #6b7280;
    border-top: 1px solid #e2e4e9;
}
"""


class ConnectionState:
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    ERROR = "error"


class MainWindow(QMainWindow):
    from openvpn3_client import OpenVPN3Client

    def __init__(self):
        super().__init__()
        self.ovpn = self.OpenVPN3Client()
        self.active_connection_path = None

        self.setWindowTitle("OpenVPN 3")
        self.setWindowIcon(QIcon.fromTheme("network-vpn"))
        self.resize(440, 560)
        self.setMinimumSize(380, 480)
        self.setStyleSheet(STYLESHEET)

        # ---- State ----
        self.state = ConnectionState.DISCONNECTED
        self.current_profile = None
        self.connection_info = None
        self.last_error = None

        self._status_timer = QTimer(self)
        self._status_timer.timeout.connect(self._poll_connection_status)
        self._connect_clock = QElapsedTimer()

        self._build_ui()
        self._refresh_profiles()
        self.tray_icon = None
        self._create_tray_icon()
        self._connect_signals()
        self._adopt_existing_sessions()
        self._update_ui()
        self.setAttribute(Qt.WA_QuitOnClose, False)

    def closeEvent(self, event):
        self.tray_icon.hide()
        event.accept()

    def _adopt_existing_sessions(self):
        """
        Sessions left over from a previous run: adopt a live connection,
        remove anything half-open or failed so it cannot block new attempts.
        """
        try:
            sessions = self.ovpn.list_sessions()
        except Exception:
            return

        for sess in sessions:
            if sess["minor"] == "CONN_CONNECTED" and self.active_connection_path is None:
                self.active_connection_path = sess["path"]
                self.current_profile = sess["config_name"]
                self.state = ConnectionState.CONNECTED
                try:
                    self.connection_info = self.ovpn.get_connection_info(sess["path"])
                except Exception:
                    self.connection_info = None
                self._status_timer.start(2000)
            else:
                self.ovpn.cleanup_session(sess["path"])

    def _on_quit(self):
        if self.state in (ConnectionState.CONNECTED, ConnectionState.CONNECTING):
            self._disconnect()
        self.tray_icon.hide()
        QApplication.instance().quit()

    # =========================
    # System Tray
    # =========================

    def _create_tray_icon(self):
        if self.tray_icon is not None:
            return

        self.tray_icon = QSystemTrayIcon(self)
        self.tray_icon.setIcon(QIcon.fromTheme("network-vpn"))
        self.tray_icon.setToolTip("OpenVPN 3")

        # Menu (right-click only)
        self.tray_menu = QMenu()

        self.action_show = QAction("Show Window")
        self.action_connect = QAction("Connect")
        self.action_disconnect = QAction("Disconnect")
        self.action_quit = QAction("Quit")

        self.action_show.triggered.connect(self._toggle_window)
        self.action_connect.triggered.connect(self._on_tray_connect)
        self.action_disconnect.triggered.connect(self._disconnect)
        self.action_quit.triggered.connect(self._on_quit)

        self.tray_menu.addAction(self.action_show)
        self.tray_menu.addSeparator()
        self.tray_menu.addAction(self.action_connect)
        self.tray_menu.addAction(self.action_disconnect)
        self.tray_menu.addSeparator()
        self.tray_menu.addAction(self.action_quit)

        self.tray_icon.setContextMenu(self.tray_menu)

        # Left click toggles window (important for Cinnamon)
        self.tray_icon.activated.connect(self._on_tray_activated)

        self.tray_icon.show()



    # =========================
    # UI Construction
    # =========================

    def _build_ui(self):
        central = QWidget()
        central.setObjectName("central")
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(18, 18, 18, 14)
        main_layout.setSpacing(14)

        # ---- Header ----
        header_layout = QHBoxLayout()
        header_layout.setSpacing(10)

        logo_label = QLabel()
        logo_label.setPixmap(QIcon.fromTheme("network-vpn").pixmap(28, 28))

        title_box = QVBoxLayout()
        title_box.setSpacing(0)
        title_label = QLabel("OpenVPN 3")
        title_label.setObjectName("title")
        subtitle_label = QLabel("VPN connection manager")
        subtitle_label.setObjectName("subtitle")
        title_box.addWidget(title_label)
        title_box.addWidget(subtitle_label)

        header_layout.addWidget(logo_label)
        header_layout.addLayout(title_box)
        header_layout.addStretch()

        # ---- Status Panel ----
        status_group = QGroupBox("Connection Status")
        status_layout = QVBoxLayout()
        status_layout.setSpacing(4)

        self.status_label = QLabel()
        self.status_label.setObjectName("statusLabel")
        self.profile_label = QLabel("Profile: —")
        self.profile_label.setObjectName("detailLabel")
        self.server_label = QLabel("Server: —")
        self.server_label.setObjectName("detailLabel")
        self.server_label.setWordWrap(True)
        self.ip_label = QLabel("IP: —")
        self.ip_label.setObjectName("detailLabel")

        self.connect_button = QPushButton()
        self.connect_button.setObjectName("primaryButton")
        self.connect_button.setFixedHeight(36)
        self.connect_button.setCursor(Qt.PointingHandCursor)

        status_layout.addWidget(self.status_label)
        status_layout.addWidget(self.profile_label)
        status_layout.addWidget(self.server_label)
        status_layout.addWidget(self.ip_label)
        status_layout.addSpacing(10)
        status_layout.addWidget(self.connect_button)

        status_group.setLayout(status_layout)

        # ---- Profiles List ----
        profiles_label = QLabel("VPN Profiles")
        profiles_label.setObjectName("title")

        self.profile_list = QListWidget()
        self.profile_list.setAlternatingRowColors(False)

        # ---- Buttons Row ----
        buttons_layout = QHBoxLayout()
        buttons_layout.setSpacing(8)

        self.btn_import = QPushButton(QIcon.fromTheme("document-open"), "Import…")
        self.btn_import.setCursor(Qt.PointingHandCursor)
        self.btn_remove = QPushButton(QIcon.fromTheme("list-remove"), "Remove")
        self.btn_remove.setObjectName("dangerButton")
        self.btn_remove.setCursor(Qt.PointingHandCursor)

        buttons_layout.addStretch()
        buttons_layout.addWidget(self.btn_import)
        buttons_layout.addWidget(self.btn_remove)

        # ---- Assemble ----
        main_layout.addLayout(header_layout)
        main_layout.addWidget(status_group)
        main_layout.addWidget(profiles_label)
        main_layout.addWidget(self.profile_list)
        main_layout.addLayout(buttons_layout)

        self.setCentralWidget(central)

        self.setStatusBar(QStatusBar())
        self.statusBar().showMessage("Ready")

    def _connect_signals(self):
        self.connect_button.clicked.connect(self._on_connect_clicked)
        self.btn_import.clicked.connect(self._on_import_clicked)
        self.btn_remove.clicked.connect(self._on_remove_clicked)

    # =========================
    # Profile Management
    # =========================

    def _refresh_profiles(self):
        self.profile_list.clear()
        for profile in self.ovpn.list_profiles():
            item = QListWidgetItem(profile["name"])
            item.setData(Qt.UserRole, profile["path"])
            self.profile_list.addItem(item)

    def _on_import_clicked(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Import OpenVPN Profile", "", "OpenVPN config (*.ovpn *.conf);;All files (*)"
        )
        if not file_path:
            return

        try:
            with open(file_path, "r") as f:
                config_text = f.read()
        except OSError as e:
            self.statusBar().showMessage(f"Could not read file: {e}")
            return

        name = os.path.splitext(os.path.basename(file_path))[0]
        try:
            self.ovpn.import_profile(name, config_text)
        except Exception as e:
            self.statusBar().showMessage(f"Import failed: {e}")
            return

        self._refresh_profiles()
        self.statusBar().showMessage(f"Imported {name}")

    def _on_remove_clicked(self):
        item = self.profile_list.currentItem()
        if not item:
            self.statusBar().showMessage("No profile selected")
            return

        if QMessageBox.question(
            self, "Remove Profile", f"Remove profile '{item.text()}'?"
        ) != QMessageBox.Yes:
            return

        try:
            self.ovpn.remove_profile(item.data(Qt.UserRole))
        except Exception as e:
            self.statusBar().showMessage(f"Remove failed: {e}")
            return

        self._refresh_profiles()

    def _build_input_dialog(self, title):
        dialog = QInputDialog(self)
        dialog.setWindowTitle(title)
        dialog.setMinimumSize(420, 160)
        dialog.setStyleSheet(STYLESHEET + """
            QInputDialog QLabel {
                font-size: 14px;
                color: #374151;
                padding-bottom: 4px;
            }
            QLineEdit, QComboBox {
                font-size: 14px;
                padding: 8px 10px;
                border: 1px solid #d1d5db;
                border-radius: 6px;
                min-height: 22px;
            }
        """)
        return dialog

    def _prompt_credentials(self, label, is_password):
        dialog = self._build_input_dialog("Authentication Required")
        dialog.setLabelText(label)
        dialog.setTextEchoMode(QLineEdit.Password if is_password else QLineEdit.Normal)
        if dialog.exec() != QInputDialog.Accepted:
            raise RuntimeError("Authentication cancelled")
        return dialog.textValue()

    # =========================
    # State Machine Logic
    # =========================

    def _on_connect_clicked(self):
        if self.state == ConnectionState.DISCONNECTED:
            self._start_connect()
        elif self.state in (ConnectionState.CONNECTED, ConnectionState.CONNECTING):
            self._disconnect()

    def _on_tray_connect(self):
        if self.state not in (ConnectionState.DISCONNECTED, ConnectionState.ERROR):
            return

        profiles = self.ovpn.list_profiles()
        if not profiles:
            self._notify("OpenVPN 3", "No VPN profiles configured")
            return

        names = [p["name"] for p in profiles]
        current_item = self.profile_list.currentItem()
        default_index = names.index(current_item.text()) if current_item and current_item.text() in names else 0

        dialog = self._build_input_dialog("Connect to VPN")
        dialog.setLabelText("Select a profile to connect:")
        dialog.setComboBoxItems(names)
        dialog.setComboBoxEditable(False)
        dialog.setTextValue(names[default_index])
        if dialog.exec() != QInputDialog.Accepted:
            return
        name = dialog.textValue()

        cfg_path = next(p["path"] for p in profiles if p["name"] == name)
        for i in range(self.profile_list.count()):
            if self.profile_list.item(i).text() == name:
                self.profile_list.setCurrentRow(i)
                break

        self._start_connect(name, cfg_path)

    def _start_connect(self, profile_name=None, cfg_path=None):
        if self.state not in (ConnectionState.DISCONNECTED, ConnectionState.ERROR):
            return

        if profile_name is None or cfg_path is None:
            item = self.profile_list.currentItem()
            if not item:
                self._notify("OpenVPN 3", "No profile selected")
                return
            profile_name = item.text()
            cfg_path = item.data(Qt.UserRole)

        self.current_profile = profile_name
        self.state = ConnectionState.CONNECTING
        self._update_ui()

        try:
            self.active_connection_path = self.ovpn.connect_profile(
                cfg_path, credential_prompt=self._prompt_credentials
            )
        except Exception as e:
            self._fail(f"Connection failed: {e}")
            return

        self._connect_clock.start()
        self._status_timer.start(1000)

    def _poll_connection_status(self):
        try:
            status = self.ovpn.get_connection_status(self.active_connection_path)
        except Exception as e:
            self._fail(f"Lost contact with VPN backend: {e}")
            return

        minor = status["minor"]

        if minor == "CONN_CONNECTED":
            if self.state != ConnectionState.CONNECTED:
                self.state = ConnectionState.CONNECTED
                try:
                    self.connection_info = self.ovpn.get_connection_info(self.active_connection_path)
                except Exception:
                    self.connection_info = None
                self._status_timer.setInterval(2000)
                self._update_ui()
        elif minor in ("CONN_FAILED", "CONN_AUTH_FAILED"):
            self._status_timer.stop()
            self._fail(status["message"] or "Connection failed")
        elif minor in ("CONN_DISCONNECTED", "SESS_REMOVED"):
            self.state = ConnectionState.DISCONNECTED
            self.active_connection_path = None
            self.connection_info = None
            self._status_timer.stop()
            self._update_ui()
        elif self.state == ConnectionState.CONNECTING:
            if self._connect_clock.elapsed() > CONNECT_TIMEOUT_MS:
                self._status_timer.stop()
                self._fail(f"Timed out after {CONNECT_TIMEOUT_MS // 1000} seconds")
            else:
                self._update_ui()

    def _fail(self, message):
        self._status_timer.stop()
        if self.active_connection_path:
            # Remove the dead session so it cannot block the next attempt.
            self.ovpn.cleanup_session(self.active_connection_path)
        self.state = ConnectionState.ERROR
        self.last_error = message
        self.active_connection_path = None
        self._update_ui()
        self._notify("OpenVPN 3 – Connection Failed", message)
        self.show()
        self.raise_()
        self.activateWindow()
        QMessageBox.critical(self, "Connection Failed", message)

    def _disconnect(self):
        if self.state not in (ConnectionState.CONNECTED, ConnectionState.CONNECTING):
            return

        self._status_timer.stop()
        if self.active_connection_path:
            try:
                self.ovpn.disconnect_connection(self.active_connection_path)
            except Exception as e:
                self._notify("OpenVPN 3", f"Disconnect failed: {e}")
        self.active_connection_path = None
        self.state = ConnectionState.DISCONNECTED
        self.current_profile = None
        self.connection_info = None
        self.last_error = None
        self._update_ui()


    # =========================
    # UI Update (single source of truth)
    # =========================

    def _update_ui(self):
        if self.state == ConnectionState.DISCONNECTED:
            self.status_label.setText("● Disconnected")
            self.status_label.setStyleSheet("color: gray; font-weight: bold;")

            self.profile_label.setText("Profile: —")
            self.server_label.setText("Server: —")
            self.ip_label.setText("IP: —")

            self.connect_button.setText("Connect")
            self.connect_button.setEnabled(True)

            self.statusBar().showMessage("Disconnected")

        elif self.state == ConnectionState.CONNECTING:
            self.status_label.setText("● Connecting…")
            self.status_label.setStyleSheet("color: orange; font-weight: bold;")

            self.profile_label.setText(f"Profile: {self.current_profile}")
            self.server_label.setText("Server: resolving…")
            self.ip_label.setText("IP: —")

            self.connect_button.setText("Cancel")
            self.connect_button.setEnabled(True)

            self.statusBar().showMessage("Connecting…")

        elif self.state == ConnectionState.CONNECTED:
            self.status_label.setText("● Connected")
            self.status_label.setStyleSheet("color: green; font-weight: bold;")

            self.profile_label.setText(f"Profile: {self.current_profile}")
            if self.connection_info:
                self.server_label.setText(f"Server: {self.connection_info['name']}")
                self.ip_label.setText(
                    f"IP: {self.connection_info['ip']}:{self.connection_info['port']} "
                    f"({self.connection_info['proto']})"
                )
            else:
                self.server_label.setText("Server: —")
                self.ip_label.setText("IP: —")

            self.connect_button.setText("Disconnect")
            self.connect_button.setEnabled(True)

            self.statusBar().showMessage("Connected")

        elif self.state == ConnectionState.ERROR:
            self.status_label.setText("● Error")
            self.status_label.setStyleSheet("color: red; font-weight: bold;")

            self.profile_label.setText(f"Profile: {self.current_profile or '—'}")
            self.server_label.setText(f"Reason: {self.last_error or 'Unknown error'}")
            self.ip_label.setText("IP: —")

            self.connect_button.setText("Connect")
            self.connect_button.setEnabled(True)

            self.statusBar().showMessage(f"Connection error: {self.last_error or 'Unknown error'}")
        self._update_tray()

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self._toggle_window()

    def _toggle_window(self):
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.raise_()
            self.activateWindow()

    def _notify(self, title, message):
        self.statusBar().showMessage(message)
        self.tray_icon.showMessage(title, message, QSystemTrayIcon.Information, 4000)

    def _update_tray(self):
        can_connect = self.state in (ConnectionState.DISCONNECTED, ConnectionState.ERROR)
        self.action_connect.setEnabled(can_connect)
        self.action_disconnect.setEnabled(not can_connect)

        if self.state == ConnectionState.DISCONNECTED:
            self.tray_icon.setToolTip("OpenVPN 3 – Disconnected")
            self.tray_icon.setIcon(QIcon.fromTheme("network-vpn"))

        elif self.state == ConnectionState.CONNECTING:
            self.tray_icon.setToolTip("OpenVPN 3 – Connecting")
            self.tray_icon.setIcon(QIcon.fromTheme("network-vpn-acquiring"))

        elif self.state == ConnectionState.CONNECTED:
            self.tray_icon.setToolTip("OpenVPN 3 – Connected")
            self.tray_icon.setIcon(QIcon.fromTheme("network-vpn"))

        elif self.state == ConnectionState.ERROR:
            self.tray_icon.setToolTip("OpenVPN 3 – Error")
            self.tray_icon.setIcon(QIcon.fromTheme("dialog-error"))
