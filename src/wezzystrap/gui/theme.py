"""Theme management for PyQt6."""

import sys
from dataclasses import dataclass
from typing import ClassVar

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import QApplication


@dataclass(frozen=True)
class PanelThemeColors:
    """Resolved colors for custom-painted tab panels."""

    section_background: QColor
    section_border: QColor
    container_background_css: str


WEZZYSTRAP_QSS = """
QWidget {
    color: #f4eaff;
}

QPushButton {
    background: rgba(48, 20, 73, 225);
    color: #eee2f8;
    border: 1px solid rgba(151, 78, 219, 155);
    border-radius: 6px;
    padding: 6px 12px;
}

QPushButton:hover {
    background: rgba(78, 31, 116, 235);
    border-color: #b56cff;
}

QPushButton:pressed {
    background: rgba(35, 13, 57, 240);
}

QPushButton:disabled {
    background: rgba(40, 18, 60, 150);
    color: #7c6b8a;
    border-color: rgba(151, 78, 219, 70);
}

QPushButton#Primary {
    background: #8f45d6;
    color: #ffffff;
    border: 1px solid #bd7cff;
    font-weight: 700;
}

QPushButton#Primary:hover {
    background: #a85bea;
}

QPushButton#Danger {
    background: rgba(75, 20, 58, 225);
    color: #ffb9df;
    border-color: #a83b78;
}

QPushButton#Danger:hover {
    background: rgba(105, 27, 78, 235);
    border-color: #d15c9e;
}

QWidget#WezzyTitleBar {
    background: rgba(28, 10, 48, 225);
    border-bottom: 1px solid rgba(173, 92, 255, 150);
    border-top-left-radius: 10px;
    border-top-right-radius: 10px;
}

QLabel#WezzyTitle {
    font-size: 15px;
    font-weight: 700;
    color: #ffffff;
}

QLabel#WezzySubtitle {
    color: #c3a7d8;
    font-size: 11px;
}

QPushButton#WezzyTitleBarButton {
    background: transparent;
    border: none;
    border-radius: 0px;
    color: #d9c0e7;
    font-size: 13px;
    padding: 0px;
}

QPushButton#WezzyTitleBarButton:hover {
    background: rgba(89, 38, 125, 150);
    color: #ffffff;
}

QPushButton#WezzyTitleBarButtonDanger:hover {
    background: #e64545;
    color: #ffffff;
}

QFrame#WezzySidebar {
    background: rgba(28, 10, 48, 215);
    border-right: 1px solid rgba(173, 92, 255, 130);
    border-bottom-left-radius: 10px;
}

QLabel#WezzyAvatar {
    background: rgba(16, 5, 27, 145);
    border: 1px solid rgba(181, 108, 255, 150);
    border-radius: 9px;
    padding: 2px;
}

QPushButton#WezzyNav {
    text-align: left;
    padding: 8px 10px;
    min-height: 30px;
    background: transparent;
    border: none;
    border-radius: 0px;
    color: #b99acb;
}

QPushButton#WezzyNav:hover {
    background: rgba(89, 38, 125, 150);
    color: #ffffff;
}

QPushButton#WezzyNav:checked {
    background: rgba(104, 44, 145, 190);
    color: #ffffff;
    border-left: 3px solid #c27cff;
}

QWidget#WezzyContentArea {
    background: rgba(19, 8, 31, 205);
    border-bottom-right-radius: 10px;
}

QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox, QDoubleSpinBox,
QTableWidget, QTableView, QListWidget, QListView, QTreeWidget, QTreeView {
    background: rgba(19, 8, 31, 205);
    color: #f1e8f7;
    border: 1px solid rgba(151, 78, 219, 145);
    border-radius: 6px;
    selection-background-color: rgba(116, 54, 165, 220);
    selection-color: white;
}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    padding: 5px 8px;
}

QPlainTextEdit, QTextEdit {
    padding: 6px;
}

QComboBox QAbstractItemView {
    background: #21102e;
    color: #f3e9f8;
    selection-background-color: #7134a3;
}

QTableWidget, QTableView {
    gridline-color: rgba(125, 60, 169, 120);
    alternate-background-color: rgba(43, 17, 61, 150);
}

QTableWidget::item, QTableView::item {
    border-bottom: 1px solid rgba(151, 78, 219, 70);
    padding: 2px 4px;
}

QHeaderView::section {
    background: rgba(42, 17, 60, 230);
    color: #c5a8d5;
    padding: 6px;
    border: none;
    border-bottom: 1px solid rgba(151, 78, 219, 150);
}

QHeaderView::section:vertical {
    background: rgba(24, 9, 37, 230);
    color: #8a7397;
    padding: 2px;
}

QTabWidget::pane {
    background: transparent;
    border: 1px solid rgba(151, 78, 219, 125);
    border-radius: 7px;
}

QTabBar::tab {
    background: rgba(30, 11, 47, 220);
    color: #b99acb;
    padding: 8px 14px;
    border: none;
}

QTabBar::tab:selected {
    color: #ffffff;
    background: rgba(81, 34, 112, 225);
}

QGroupBox {
    background: rgba(31, 12, 47, 175);
    border: 1px solid rgba(151, 78, 219, 140);
    border-radius: 8px;
    margin-top: 10px;
    padding: 12px;
    font-weight: 600;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 5px;
    color: #d9c0e7;
}

QCheckBox, QRadioButton {
    color: #e1d1e9;
    spacing: 8px;
}

QProgressBar {
    background: rgba(26, 9, 40, 215);
    border: 1px solid rgba(151, 78, 219, 145);
    border-radius: 5px;
    height: 10px;
    text-align: center;
}

QProgressBar::chunk {
    background: #a85bea;
    border-radius: 4px;
}

QSplitter::handle {
    background: rgba(151, 78, 219, 130);
}

QScrollArea {
    background: transparent;
    border: none;
}

QScrollBar:vertical {
    background: rgba(18, 6, 29, 170);
    width: 9px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background: rgba(142, 69, 199, 190);
    min-height: 30px;
    border-radius: 4px;
}

QScrollBar:horizontal {
    background: rgba(18, 6, 29, 170);
    height: 9px;
    margin: 0;
}

QScrollBar::handle:horizontal {
    background: rgba(142, 69, 199, 190);
    min-width: 30px;
    border-radius: 4px;
}

QMenu {
    background: #21102e;
    color: #f3e9f8;
    border: 1px solid rgba(151, 78, 219, 145);
}

QMenu::item:selected {
    background: rgba(116, 54, 165, 220);
}
"""


class ThemeManager:
    """Manages application theme."""

    _system_style_name: ClassVar[str | None] = None
    _current_theme: ClassVar[str] = 'System'

    @staticmethod
    def apply_theme(theme: str) -> None:
        """Apply a theme to the application."""
        app = QApplication.instance()
        if not isinstance(app, QApplication):
            return

        ThemeManager._remember_system_theme(app)
        ThemeManager._current_theme = theme

        if theme == 'Wezzystrap':
            ThemeManager._apply_wezzystrap_theme(app)
        elif theme == 'System':
            app.setStyleSheet('')
            ThemeManager._apply_system_theme(app)
        else:
            app.setStyleSheet('')
            ThemeManager._apply_forced_theme(app, theme)

        ThemeManager._refresh_widgets(app)

    @staticmethod
    def _remember_system_theme(app: QApplication) -> None:
        if ThemeManager._system_style_name is not None:
            return

        style = app.style()
        ThemeManager._system_style_name = style.objectName() if style else None

    @staticmethod
    def _apply_system_theme(app: QApplication) -> None:
        ThemeManager._set_color_scheme(app, 'Unknown')

        if sys.platform.startswith('linux'):
            current_style = app.style()
            current_style_name = current_style.objectName() if current_style else None
            if (
                ThemeManager._system_style_name
                and current_style_name != ThemeManager._system_style_name
            ):
                app.setStyle(ThemeManager._system_style_name)
            app.setPalette(QPalette())
            return

        app.setStyle('Fusion')
        app.setPalette(app.style().standardPalette())

    @staticmethod
    def _apply_wezzystrap_theme(app: QApplication) -> None:
        app.setStyle('Fusion')
        ThemeManager._set_color_scheme(app, 'Dark')
        app.setPalette(ThemeManager._wezzystrap_palette())
        app.setStyleSheet(WEZZYSTRAP_QSS)

    @staticmethod
    def _wezzystrap_palette() -> QPalette:
        palette = QPalette()
        text = QColor('#f4eaff')
        palette.setColor(QPalette.ColorRole.Window, QColor('#1c0a30'))
        palette.setColor(QPalette.ColorRole.WindowText, text)
        palette.setColor(QPalette.ColorRole.Base, QColor('#13081f'))
        palette.setColor(QPalette.ColorRole.AlternateBase, QColor('#2b113d'))
        palette.setColor(QPalette.ColorRole.ToolTipBase, QColor('#21102e'))
        palette.setColor(QPalette.ColorRole.ToolTipText, text)
        palette.setColor(QPalette.ColorRole.Text, text)
        palette.setColor(QPalette.ColorRole.Button, QColor('#301449'))
        palette.setColor(QPalette.ColorRole.ButtonText, text)
        palette.setColor(QPalette.ColorRole.BrightText, QColor('#ffffff'))
        palette.setColor(QPalette.ColorRole.Link, QColor('#c27cff'))
        palette.setColor(QPalette.ColorRole.Highlight, QColor('#7436a5'))
        palette.setColor(QPalette.ColorRole.HighlightedText, QColor('#ffffff'))
        palette.setColor(QPalette.ColorRole.PlaceholderText, ThemeManager._placeholder_color(text))
        palette.setColor(QPalette.ColorRole.Light, QColor('#4e1f74'))
        palette.setColor(QPalette.ColorRole.Midlight, QColor('#3a1856'))
        palette.setColor(QPalette.ColorRole.Dark, QColor('#12071d'))
        palette.setColor(QPalette.ColorRole.Mid, QColor('#26102f'))
        palette.setColor(QPalette.ColorRole.Shadow, QColor('#0a0412'))
        palette.setColor(
            QPalette.ColorGroup.Disabled,
            QPalette.ColorRole.Text,
            QColor('#7c6b8a'),
        )
        palette.setColor(
            QPalette.ColorGroup.Disabled,
            QPalette.ColorRole.ButtonText,
            QColor('#7c6b8a'),
        )
        palette.setColor(
            QPalette.ColorGroup.Disabled,
            QPalette.ColorRole.WindowText,
            QColor('#7c6b8a'),
        )
        palette.setColor(
            QPalette.ColorGroup.Disabled,
            QPalette.ColorRole.HighlightedText,
            QColor('#f4eaff'),
        )
        return palette

    @staticmethod
    def _apply_forced_theme(app: QApplication, theme: str) -> None:
        app.setStyle('Fusion')
        if theme == 'Dark':
            ThemeManager._set_color_scheme(app, 'Dark')
            app.setPalette(ThemeManager._dark_palette())
        elif theme == 'Light':
            ThemeManager._set_color_scheme(app, 'Light')
            app.setPalette(ThemeManager._light_palette())
        else:
            app.setPalette(app.style().standardPalette())

    @staticmethod
    def _dark_palette() -> QPalette:
        palette = QPalette()
        text = QColor('#f0f0f0')
        palette.setColor(QPalette.ColorRole.Window, QColor('#323232'))
        palette.setColor(QPalette.ColorRole.WindowText, text)
        palette.setColor(QPalette.ColorRole.Base, QColor('#242424'))
        palette.setColor(QPalette.ColorRole.AlternateBase, QColor('#2b2b2b'))
        palette.setColor(QPalette.ColorRole.ToolTipBase, QColor('#ffffdc'))
        palette.setColor(QPalette.ColorRole.ToolTipText, QColor('#000000'))
        palette.setColor(QPalette.ColorRole.Text, text)
        palette.setColor(QPalette.ColorRole.Button, QColor('#323232'))
        palette.setColor(QPalette.ColorRole.ButtonText, text)
        palette.setColor(QPalette.ColorRole.BrightText, QColor('#4b4b4b'))
        palette.setColor(QPalette.ColorRole.Link, QColor('#308cc6'))
        palette.setColor(QPalette.ColorRole.Highlight, QColor('#308cc6'))
        palette.setColor(QPalette.ColorRole.HighlightedText, text)
        palette.setColor(QPalette.ColorRole.PlaceholderText, ThemeManager._placeholder_color(text))
        palette.setColor(QPalette.ColorRole.Light, QColor('#4b4b4b'))
        palette.setColor(QPalette.ColorRole.Midlight, QColor('#2a2a2a'))
        palette.setColor(QPalette.ColorRole.Dark, QColor('#212121'))
        palette.setColor(QPalette.ColorRole.Mid, QColor('#262626'))
        palette.setColor(QPalette.ColorRole.Shadow, QColor('#191919'))
        palette.setColor(
            QPalette.ColorGroup.Disabled,
            QPalette.ColorRole.Text,
            QColor('#828282'),
        )
        palette.setColor(
            QPalette.ColorGroup.Disabled,
            QPalette.ColorRole.ButtonText,
            QColor('#828282'),
        )
        palette.setColor(
            QPalette.ColorGroup.Disabled,
            QPalette.ColorRole.WindowText,
            QColor('#828282'),
        )
        palette.setColor(
            QPalette.ColorGroup.Disabled,
            QPalette.ColorRole.HighlightedText,
            QColor('#f0f0f0'),
        )
        return palette

    @staticmethod
    def _light_palette() -> QPalette:
        palette = QPalette()
        text = QColor('#000000')
        palette.setColor(QPalette.ColorRole.Window, QColor('#efefef'))
        palette.setColor(QPalette.ColorRole.WindowText, text)
        palette.setColor(QPalette.ColorRole.Base, QColor('#ffffff'))
        palette.setColor(QPalette.ColorRole.AlternateBase, QColor('#f7f7f7'))
        palette.setColor(QPalette.ColorRole.ToolTipBase, QColor('#ffffdc'))
        palette.setColor(QPalette.ColorRole.ToolTipText, QColor('#000000'))
        palette.setColor(QPalette.ColorRole.Text, text)
        palette.setColor(QPalette.ColorRole.Button, QColor('#efefef'))
        palette.setColor(QPalette.ColorRole.ButtonText, text)
        palette.setColor(QPalette.ColorRole.BrightText, QColor('#ffffff'))
        palette.setColor(QPalette.ColorRole.Link, QColor('#0000ff'))
        palette.setColor(QPalette.ColorRole.Highlight, QColor('#308cc6'))
        palette.setColor(QPalette.ColorRole.HighlightedText, QColor('#ffffff'))
        palette.setColor(QPalette.ColorRole.PlaceholderText, ThemeManager._placeholder_color(text))
        palette.setColor(QPalette.ColorRole.Light, QColor('#ffffff'))
        palette.setColor(QPalette.ColorRole.Midlight, QColor('#cacaca'))
        palette.setColor(QPalette.ColorRole.Dark, QColor('#9f9f9f'))
        palette.setColor(QPalette.ColorRole.Mid, QColor('#b8b8b8'))
        palette.setColor(QPalette.ColorRole.Shadow, QColor('#767676'))
        palette.setColor(
            QPalette.ColorGroup.Disabled,
            QPalette.ColorRole.Text,
            QColor('#bebebe'),
        )
        palette.setColor(
            QPalette.ColorGroup.Disabled,
            QPalette.ColorRole.ButtonText,
            QColor('#bebebe'),
        )
        palette.setColor(
            QPalette.ColorGroup.Disabled,
            QPalette.ColorRole.WindowText,
            QColor('#bebebe'),
        )
        palette.setColor(
            QPalette.ColorGroup.Disabled,
            QPalette.ColorRole.HighlightedText,
            QColor('#ffffff'),
        )
        return palette

    @staticmethod
    def _placeholder_color(text_color: QColor) -> QColor:
        color = QColor(text_color)
        color.setAlpha(128)
        return color

    @staticmethod
    def _set_color_scheme(app: QApplication, color_scheme_name: str) -> None:
        color_scheme = ThemeManager._qt_color_scheme(color_scheme_name)
        if color_scheme is None:
            return

        style_hints = app.styleHints()
        set_color_scheme = getattr(style_hints, 'setColorScheme', None)
        if callable(set_color_scheme):
            set_color_scheme(color_scheme)

    @staticmethod
    def _qt_color_scheme(color_scheme_name: str):
        color_scheme_type = getattr(Qt, 'ColorScheme', None)
        return getattr(color_scheme_type, color_scheme_name, None)

    @staticmethod
    def _refresh_widgets(app: QApplication) -> None:
        for widget in app.allWidgets():
            style = widget.style()
            if style:
                style.unpolish(widget)
                style.polish(widget)
            widget.update()

    @staticmethod
    def panel_colors(palette: QPalette | None = None) -> PanelThemeColors:
        """Return colors for custom panels without losing forced-theme styling.

        The forced Light/Dark themes keep the previous Wezzystrap look. System
        follows the active Qt palette so Linux desktop themes can supply their
        own colors.
        """
        app = QApplication.instance()
        if palette is None:
            if isinstance(app, QApplication):
                palette = app.palette()
            else:
                palette = QPalette()

        if ThemeManager._current_theme == 'Wezzystrap':
            return PanelThemeColors(
                section_background=QColor(31, 12, 47, 175),
                section_border=QColor(151, 78, 219, 140),
                container_background_css='background-color: rgba(19, 8, 31, 205);',
            )

        if ThemeManager._current_theme == 'System':
            return PanelThemeColors(
                section_background=palette.alternateBase().color(),
                section_border=palette.mid().color(),
                container_background_css='background-color: palette(alternate-base);',
            )

        is_dark = ThemeManager._current_theme == 'Dark'
        return PanelThemeColors(
            section_background=QColor('#272727') if is_dark else QColor('#f0f0f0'),
            section_border=QColor('#3a3a3a') if is_dark else QColor('#d0d0d0'),
            container_background_css=(
                'background-color: rgb(64, 64, 64);'
                if is_dark
                else 'background-color: palette(alternate-base);'
            ),
        )
