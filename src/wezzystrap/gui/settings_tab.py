"""Settings tab – mirrors all settings available in the system tray menu."""

from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..gui.theme import ThemeManager
from ..utils import delete_cache, log_buffer
from ..utils.threading import run_in_thread
from .modifications_tab import CollapsibleSection


class SettingsTab(QWidget):
    """Settings tab exposing all options found in the system tray Settings menu."""

    def __init__(self, config_manager, system_tray=None, parent=None):
        super().__init__(parent)
        self._config = config_manager
        self._tray = system_tray
        self._setup_ui()

    # UI construction

    def _setup_ui(self):
        outer = QVBoxLayout()
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        container.setObjectName('_WezzystrapSettingsContainer')
        self._settings_container = container
        self._container_layout = QVBoxLayout()
        self._container_layout.setSpacing(10)
        self._container_layout.setContentsMargins(10, 10, 10, 10)

        self._container_layout.addWidget(self._build_appearance_section())
        self._container_layout.addWidget(self._build_convenience_section())
        self._container_layout.addStretch()

        container.setLayout(self._container_layout)

        footer_widget = QWidget()
        footer_widget.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self._footer_widget = footer_widget
        footer_layout = QHBoxLayout(footer_widget)
        footer_layout.setContentsMargins(8, 4, 8, 4)
        self._status_label = QLabel('')
        self._status_label.setStyleSheet('color: #888;')
        footer_layout.addWidget(self._status_label)
        footer_layout.addStretch()
        clear_cache_btn = QPushButton('Clear Cache')
        clear_cache_btn.clicked.connect(self._clear_roblox_cache)
        footer_layout.addWidget(clear_cache_btn)

        scroll.setWidget(container)
        outer.addWidget(scroll)
        outer.addWidget(footer_widget)
        self.setLayout(outer)
        self._update_container_bg()

    def changeEvent(self, a0: QEvent | None):
        super().changeEvent(a0)
        if a0 is not None and a0.type() == QEvent.Type.PaletteChange:
            self._update_container_bg()

    # Appearance

    def _build_appearance_section(self) -> CollapsibleSection:
        section = CollapsibleSection('Appearance', expanded=True)

        self._theme_buttons: dict[str, QCheckBox] = {}
        btn_group = QButtonGroup(self)
        btn_group.setExclusive(True)
        theme_row = QHBoxLayout()
        theme_row.setContentsMargins(0, 0, 0, 0)
        current_theme = self._config.theme
        for name in ('System', 'Light', 'Dark', 'Wezzystrap'):
            chk = QCheckBox(name)
            chk.setChecked(name == current_theme)
            chk.toggled.connect(lambda checked, t=name: self._on_theme_toggled(checked, t))
            btn_group.addButton(chk)
            theme_row.addWidget(chk)
            self._theme_buttons[name] = chk
        theme_row.addStretch()

        row_widget = QWidget()
        row_widget.setLayout(theme_row)
        section.add_widget(row_widget)

        return section

    # Startup

    def _build_convenience_section(self) -> CollapsibleSection:
        section = CollapsibleSection('Convenience', expanded=True)

        self._auto_clear_cache_chk = QCheckBox('Auto-Clear Cache on Exit')
        self._auto_clear_cache_chk.setChecked(self._config.auto_delete_cache_on_exit)
        self._auto_clear_cache_chk.toggled.connect(self._on_auto_clear_cache_toggled)
        section.add_widget(self._auto_clear_cache_chk)

        self._clear_cache_launch_chk = QCheckBox('Clear Cache on Launch')
        self._clear_cache_launch_chk.setChecked(self._config.clear_cache_on_launch)
        self._clear_cache_launch_chk.toggled.connect(self._on_clear_cache_launch_toggled)
        section.add_widget(self._clear_cache_launch_chk)

        self._close_to_tray_chk = QCheckBox('Close to Tray')
        self._close_to_tray_chk.setChecked(self._config.close_to_tray)
        self._close_to_tray_chk.toggled.connect(self._on_close_to_tray_toggled)
        section.add_widget(self._close_to_tray_chk)

        self._always_on_top_chk = QCheckBox('Always on Top')
        self._always_on_top_chk.setChecked(self._config.always_on_top)
        self._always_on_top_chk.toggled.connect(self._on_always_on_top_toggled)
        section.add_widget(self._always_on_top_chk)

        return section

    def _update_container_bg(self):
        """Keep the Settings tab background aligned with the tab theme."""
        colors = ThemeManager.panel_colors(self.palette())
        self._settings_container.setStyleSheet(
            f'QWidget#_WezzystrapSettingsContainer {{ {colors.container_background_css} }}'
        )

    # Public

    def refresh_from_config(self):
        """Re-read all settings from config and update widgets (no signals emitted)."""
        for name, rb in self._theme_buttons.items():
            rb.blockSignals(True)
            rb.setChecked(name == self._config.theme)
            rb.blockSignals(False)

        for chk, value in [
            (self._auto_clear_cache_chk, self._config.auto_delete_cache_on_exit),
            (self._clear_cache_launch_chk, self._config.clear_cache_on_launch),
            (self._close_to_tray_chk, self._config.close_to_tray),
            (self._always_on_top_chk, self._config.always_on_top),
        ]:
            chk.blockSignals(True)
            chk.setChecked(value)
            chk.blockSignals(False)

    # Handlers

    def _clear_roblox_cache(self):
        def _delete_and_log():
            for msg in delete_cache():
                log_buffer.log('Cache', msg)

        run_in_thread(_delete_and_log)()

    def _on_theme_toggled(self, checked: bool, theme: str):
        if not checked:
            return
        ThemeManager.apply_theme(theme)
        self._config.theme = theme
        if self._tray and hasattr(self._tray, 'theme_actions'):
            for name, action in self._tray.theme_actions.items():
                action.setChecked(name == theme)

    def _on_always_on_top_toggled(self, checked: bool):
        self._config.always_on_top = checked
        if self._tray and hasattr(self._tray, 'always_on_top_action'):
            self._tray.always_on_top_action.setChecked(checked)
        if self._tray and hasattr(self._tray, 'open_windows'):
            for window in self._tray.open_windows:
                if window.isVisible():
                    flags = window.windowFlags()
                    if checked:
                        flags |= Qt.WindowType.WindowStaysOnTopHint
                    else:
                        flags &= ~Qt.WindowType.WindowStaysOnTopHint
                    window.setWindowFlags(flags)
                    window.show()

    def _on_close_to_tray_toggled(self, checked: bool):
        self._config.close_to_tray = checked
        if self._tray and hasattr(self._tray, 'close_to_tray_action'):
            self._tray.close_to_tray_action.setChecked(checked)

    def _on_auto_clear_cache_toggled(self, checked: bool):
        self._config.auto_delete_cache_on_exit = checked
        if self._tray and hasattr(self._tray, 'auto_delete_cache_action'):
            self._tray.auto_delete_cache_action.setChecked(checked)

    def _on_clear_cache_launch_toggled(self, checked: bool):
        self._config.clear_cache_on_launch = checked
        if self._tray and hasattr(self._tray, 'clear_cache_action'):
            self._tray.clear_cache_action.setChecked(checked)

