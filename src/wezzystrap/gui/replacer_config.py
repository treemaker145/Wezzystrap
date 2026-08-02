"""Dashboard window — hosts the FastFlag editor in a Wezzystrap-style frameless shell."""

import random
import sys

from PyQt6.QtCore import QByteArray, QRect, QRectF, QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QIcon, QKeySequence, QPainter, QPainterPath, QPixmap, QShortcut
from PyQt6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..utils import APP_NAME, get_icon_path, is_roblox_running, list_asset_images
from .logs import LogsPanel
from .modifications_tab import FFlagBrowserTab, ModificationsTab
from .proxy_gate import ProxyGate
from .settings_tab import SettingsTab

_PAGES = (
    ('FastFlags', 'FFlags Editor'),
    ('Console', 'Console'),
    ('Search FastFlags', 'Search FastFlags'),
    ('Settings', 'Settings'),
    ('Credits', 'Credits'),
)
_CORNER_RADIUS = 10


def _random_asset_pixmap() -> QPixmap:
    """Return a random bundled asset image, or a null pixmap if none exist."""
    images = list_asset_images()
    if not images:
        return QPixmap()
    return QPixmap(str(random.choice(images)))


class _WezzyBackground(QWidget):
    """Whole-window background: a random asset image with a purple wash over it."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('WezzyBackground')
        self._pixmap = _random_asset_pixmap()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        rect = self.rect()
        clip_path = QPainterPath()
        clip_path.addRoundedRect(QRectF(rect), _CORNER_RADIUS, _CORNER_RADIUS)
        painter.setClipPath(clip_path)

        if not self._pixmap.isNull():
            scaled = self._pixmap.scaled(
                rect.size(),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            x = (scaled.width() - rect.width()) // 2
            y = (scaled.height() - rect.height()) // 2
            source_rect = QRect(x, y, rect.width(), rect.height())
            painter.drawPixmap(rect, scaled, source_rect)
            painter.fillRect(rect, QColor(30, 10, 46, 175))
        else:
            painter.fillRect(rect, QColor('#12071d'))

        painter.end()


class _TitleBar(QFrame):
    """Custom draggable title bar used by the frameless dashboard window."""

    def __init__(self, window: QWidget, parent=None):
        super().__init__(parent)
        self._window = window
        self._drag_pos = None
        self.setObjectName('WezzyTitleBar')
        self.setFixedHeight(38)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 0, 5, 0)
        layout.setSpacing(0)

        title = QLabel(APP_NAME.upper())
        title.setObjectName('WezzyTitle')
        layout.addWidget(title)
        layout.addStretch()

        min_button = QPushButton('–')
        min_button.setObjectName('WezzyTitleBarButton')
        min_button.setFixedSize(40, 30)
        min_button.clicked.connect(window.showMinimized)
        layout.addWidget(min_button)

        close_button = QPushButton('✕')
        close_button.setObjectName('WezzyTitleBarButtonDanger')
        close_button.setFixedSize(40, 30)
        close_button.clicked.connect(window.close)
        layout.addWidget(close_button)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self._window.frameGeometry().topLeft()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self._window.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        super().mouseReleaseEvent(event)


class CreditsTab(QWidget):
    """Simple credits page."""

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.addStretch()

        credits_label = QLabel('Made by Chest and Ola')
        credits_label.setObjectName('WezzyTitle')
        credits_label.setStyleSheet('font-size: 22px;')
        credits_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(credits_label)

        top_user_label = QLabel('Top User: Saku')
        top_user_label.setObjectName('WezzySubtitle')
        top_user_label.setStyleSheet('font-size: 14px;')
        top_user_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(top_user_label)

        layout.addStretch()


class ReplacerConfigWindow(QDialog):
    """Dashboard window: frameless Wezzystrap-style shell with a sidebar-navigated stack."""

    def __init__(
        self,
        config_manager,
        proxy_master=None,
        roblox_monitor=None,
        system_tray=None,
    ):
        super().__init__()
        self.config_manager = config_manager
        self.proxy_master = proxy_master
        self.roblox_monitor = roblox_monitor
        self._system_tray = system_tray
        self._proxy_gates: list[ProxyGate] = []

        self.setWindowTitle(APP_NAME)
        self.resize(1360, 820)
        self.setMinimumSize(1200, 700)
        if sys.platform == 'darwin':
            self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)

        flags = Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
        if self.config_manager.always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        self._setup_ui()
        self._set_icon()

        # Restore geometry
        geometry_hex = self.config_manager.window_geometry
        if geometry_hex:
            self.restoreGeometry(QByteArray.fromHex(geometry_hex.encode('utf-8')))

    def closeEvent(self, event):
        """Save window geometry on close."""
        if hasattr(self, '_status_timer'):
            self._status_timer.stop()
        self.config_manager.window_geometry = self.saveGeometry().toHex().data().decode('utf-8')
        if (
            self._system_tray is not None
            and self._system_tray.config_manager.close_to_tray
            and not self._system_tray._exiting
        ):
            try:
                self._system_tray.notify_dashboard_closed()
            except Exception:
                pass
        super().closeEvent(event)

    def _set_icon(self):
        """Set window icon."""
        if icon_path := get_icon_path():
            self.setWindowIcon(QIcon(str(icon_path)))

    def _setup_ui(self):
        """Build the frameless shell: title bar + sidebar nav + stacked pages."""
        root = _WezzyBackground()

        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        outer.addWidget(_TitleBar(self))

        body = QWidget()
        body_layout = QHBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)

        body_layout.addWidget(self._build_sidebar())

        content = QWidget()
        content.setObjectName('WezzyContentArea')
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(22, 20, 22, 20)
        content_layout.setSpacing(14)

        self._page_title = QLabel(_PAGES[0][1])
        self._page_title.setObjectName('WezzyTitle')
        self._page_title.setStyleSheet('font-size: 20px;')
        content_layout.addWidget(self._page_title)

        self.stack = QStackedWidget()
        content_layout.addWidget(self.stack, 1)

        modifications_tab = ModificationsTab(
            self.roblox_monitor,
            config_manager=self.config_manager,
            proxy_master=self.proxy_master,
        )
        self.stack.addWidget(modifications_tab)

        self._console_panel = LogsPanel()
        self.stack.addWidget(self._console_panel)

        self._fflag_browser_tab = FFlagBrowserTab(
            config_manager=self.config_manager,
            proxy_master=self.proxy_master,
        )
        self.stack.addWidget(self._fflag_browser_tab)

        self._settings_tab = SettingsTab(self.config_manager, system_tray=self._system_tray)
        self.stack.addWidget(self._settings_tab)

        self._credits_tab = CreditsTab()
        self.stack.addWidget(self._credits_tab)

        body_layout.addWidget(content, 1)
        outer.addWidget(body, 1)

        dialog_layout = QVBoxLayout()
        dialog_layout.setContentsMargins(0, 0, 0, 0)
        dialog_layout.addWidget(root)
        self.setLayout(dialog_layout)
        self.set_proxy_features_enabled(self.config_manager.proxy_features_enabled)

        # Setup keyboard shortcuts
        escape_shortcut = QShortcut(QKeySequence('Escape'), self)
        escape_shortcut.activated.connect(self.close)

        self._status_timer = QTimer(self)
        self._status_timer.setInterval(2000)
        self._status_timer.timeout.connect(self._refresh_roblox_status)
        self._status_timer.start()
        self._refresh_roblox_status()

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName('WezzySidebar')
        sidebar.setFixedWidth(190)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(10, 14, 10, 14)
        layout.setSpacing(5)

        avatar = QLabel()
        avatar.setObjectName('WezzyAvatar')
        avatar.setFixedSize(168, 130)
        avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        avatar_pixmap = _random_asset_pixmap()
        if avatar_pixmap.isNull() and (icon_path := get_icon_path()):
            avatar_pixmap = QPixmap(str(icon_path))
        if not avatar_pixmap.isNull():
            avatar.setPixmap(
                avatar_pixmap.scaled(
                    150, 112,
                    Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        layout.addWidget(avatar)
        layout.addSpacing(6)

        fallback_icon = QIcon(str(icon_path)) if (icon_path := get_icon_path()) else QIcon()

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        for index, (label, page_title) in enumerate(_PAGES):
            button = QPushButton(label)
            button.setObjectName('WezzyNav')
            button.setCheckable(True)
            button.setChecked(index == 0)
            nav_pixmap = _random_asset_pixmap()
            button.setIcon(QIcon(nav_pixmap) if not nav_pixmap.isNull() else fallback_icon)
            button.setIconSize(QSize(18, 18))
            button.clicked.connect(lambda _checked=False, i=index, t=page_title: self._navigate(i, t))
            self._nav_group.addButton(button, index)
            layout.addWidget(button)

        layout.addStretch()

        self._roblox_status_label = QLabel('Roblox: checking…')
        self._roblox_status_label.setObjectName('WezzySubtitle')
        layout.addWidget(self._roblox_status_label)

        return sidebar

    def _navigate(self, index: int, page_title: str):
        self.stack.setCurrentIndex(index)
        self._page_title.setText(page_title)

    def _refresh_roblox_status(self):
        running = is_roblox_running()
        self._roblox_status_label.setText(f'Roblox: {"running" if running else "offline"}')
        color = '#72e6a3' if running else '#c3a7d8'
        self._roblox_status_label.setStyleSheet(f'color: {color}; font-size: 11px;')

    def _proxy_required(self, widget: QWidget) -> ProxyGate:
        gate = ProxyGate(widget)
        self._proxy_gates.append(gate)
        return gate

    def set_proxy_features_enabled(self, enabled: bool):
        for gate in self._proxy_gates:
            gate.set_proxy_enabled(enabled)
