"""Modifications tab — combined Fishstrap Mods + FastFlags panel."""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import partial
from pathlib import Path

from PyQt6.QtCore import (
    QEasingCurve,
    QEvent,
    QPropertyAnimation,
    Qt,
    QTimer,
    pyqtSignal,
)
from PyQt6.QtGui import QPainter
from PyQt6.QtWidgets import (
    QAbstractItemDelegate,
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..utils import APP_CACHE_DIR, log_buffer
from ..utils.http import http_get
from .theme import ThemeManager

# ═══════════════════════════════════════════════════════════════════
# _RichTextButton — QPushButton-like label that renders HTML/rich text
# ═══════════════════════════════════════════════════════════════════


class _RichTextButton(QPushButton):
    """QPushButton that draws a label and a larger suffix character, each independently
    vertically centred so mixed font sizes don't shift each other's position."""

    def __init__(
        self,
        label: str,
        suffix: str = '',
        suffix_size_offset: int = 0,
        y_offset: int = 0,
        suffix_x_offset: int = 0,
        suffix_pixel_size: int | None = None,
        parent=None,
    ):
        super().__init__(parent)
        self._label = label
        self._suffix = suffix
        self._suffix_size_offset = suffix_size_offset
        self._y_offset = y_offset
        self._suffix_x_offset = suffix_x_offset
        self._suffix_pixel_size = suffix_pixel_size
        # Non-empty text so Qt includes normal button padding in sizeHint.
        super().setText('\u200b')

    def paintEvent(self, a0):
        from PyQt6.QtGui import QFont, QFontMetrics, QPainter, QPalette
        from PyQt6.QtWidgets import QStyle, QStyleOptionButton

        opt = QStyleOptionButton()
        self.initStyleOption(opt)
        opt.text = ''
        painter = QPainter(self)
        st = self.style()
        if st is None:
            painter.end()
            return
        st.drawControl(QStyle.ControlElement.CE_PushButton, opt, painter, self)

        cr = st.subElementRect(QStyle.SubElement.SE_PushButtonContents, opt, self)
        if cr.isNull():
            cr = self.rect()

        enabled = bool(opt.state & QStyle.StateFlag.State_Enabled)
        color_grp = QPalette.ColorGroup.Normal if enabled else QPalette.ColorGroup.Disabled
        painter.setPen(self.palette().color(color_grp, QPalette.ColorRole.ButtonText))

        base_font = self.font()
        center_y = cr.y() + cr.height() / 2

        if self._suffix and (self._suffix_size_offset or self._suffix_pixel_size):
            large_font = QFont(base_font)
            if self._suffix_pixel_size:
                large_font.setPixelSize(self._suffix_pixel_size)
            else:
                pt = large_font.pointSize()
                if pt < 0:
                    pt = 9
                large_font.setPointSize(pt + self._suffix_size_offset)

            fm_base = QFontMetrics(base_font)
            fm_large = QFontMetrics(large_font)
            label_text = self._label + ' '
            label_w = fm_base.horizontalAdvance(label_text)
            arrow_w = fm_large.horizontalAdvance(self._suffix)
            start_x = int(cr.x() + (cr.width() - label_w - arrow_w) / 2)

            # baseline = center_y + (ascent - descent) / 2 centres each piece independently
            baseline_label = (
                int(center_y + (fm_base.ascent() - fm_base.descent()) / 2) + self._y_offset
            )
            baseline_arrow = (
                int(center_y + (fm_large.ascent() - fm_large.descent()) / 2) + self._y_offset
            )

            painter.setFont(base_font)
            painter.drawText(start_x, baseline_label, label_text)
            painter.setFont(large_font)
            painter.drawText(
                start_x + label_w + self._suffix_x_offset, baseline_arrow, self._suffix
            )
        else:
            fm = QFontMetrics(base_font)
            label_text = self._label + (' ' if self._suffix else '')
            label_w = fm.horizontalAdvance(label_text)
            suffix_w = fm.horizontalAdvance(self._suffix)
            w = label_w + suffix_w + (self._suffix_x_offset if self._suffix else 0)
            start_x = int(cr.x() + (cr.width() - w) / 2)
            baseline = int(center_y + (fm.ascent() - fm.descent()) / 2) + self._y_offset
            painter.setFont(base_font)
            painter.drawText(start_x, baseline, label_text)
            if self._suffix:
                painter.drawText(start_x + label_w + self._suffix_x_offset, baseline, self._suffix)

        painter.end()


# ═══════════════════════════════════════════════════════════════════
# CollapsibleSection
# ═══════════════════════════════════════════════════════════════════


class CollapsibleSection(QWidget):
    """A section with a clickable header that collapses/expands its content."""

    _EXPANDED_ARROW = '\u25bc'
    _COLLAPSED_ARROW = '\u25b6'
    _DEFAULT_ARROW_STYLE = 'border: none;'
    _WINDOWS_COLLAPSED_ARROW_SIZE = 19
    _WINDOWS_EXPANDED_ARROW_STYLE = 'font-size: 11px; border: none;'
    _WINDOWS_COLLAPSED_ARROW_STYLE = f'font-size: {_WINDOWS_COLLAPSED_ARROW_SIZE}px; border: none;'

    def __init__(
        self,
        title: str,
        parent=None,
        expanded: bool = True,
        header_widgets: list[QWidget] | None = None,
    ):
        super().__init__(parent)

        self._expanded = expanded
        self._animation: QPropertyAnimation | None = None

        # --- Header row ---
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(4, 4, 4, 4)

        self._arrow = QPushButton()
        self._arrow.setFixedSize(22, 22)
        self._arrow.setFlat(True)
        self._set_arrow_state(expanded)
        self._arrow.clicked.connect(self.toggle)
        header_layout.addWidget(self._arrow)

        self._title_label = QLabel(f'<b>{title}</b>')
        self._title_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self._title_label.mousePressEvent = lambda _: self.toggle()
        header_layout.addWidget(self._title_label)

        header_layout.addStretch()

        if header_widgets:
            for w in header_widgets:
                header_layout.addWidget(w)

        # --- Content container ---
        self._content = QWidget()
        self._content_layout = QVBoxLayout()
        self._content_layout.setContentsMargins(8, 0, 8, 8)
        self._content_layout.setSpacing(4)
        self._content.setLayout(self._content_layout)

        if not expanded:
            self._content.setMaximumHeight(0)

        # --- Separator ---
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setFrameShadow(QFrame.Shadow.Sunken)

        # --- Assemble ---
        main = QVBoxLayout()
        main.setContentsMargins(0, 0, 0, 4)
        main.setSpacing(0)
        main.addLayout(header_layout)
        main.addWidget(sep)
        main.addWidget(self._content)
        self.setLayout(main)

    def paintEvent(self, a0):  # noqa: N802
        """Draw a rounded-rect card that adapts to dark and light themes."""
        from PyQt6.QtCore import QRectF
        from PyQt6.QtGui import QPainter, QPainterPath

        colors = ThemeManager.panel_colors(self.palette())
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, 8.0, 8.0)
        painter.fillPath(path, colors.section_background)
        painter.setPen(colors.section_border)
        painter.drawPath(path)
        painter.end()

    @property
    def content_layout(self) -> QVBoxLayout:
        return self._content_layout

    def add_widget(self, widget: QWidget):
        self._content_layout.addWidget(widget)

    def _arrow_style(self, expanded: bool) -> str:
        """Return platform-specific arrow styling for Unicode triangle glyphs."""
        if os.name == 'nt':
            return (
                self._WINDOWS_EXPANDED_ARROW_STYLE
                if expanded
                else self._WINDOWS_COLLAPSED_ARROW_STYLE
            )
        return self._DEFAULT_ARROW_STYLE

    def _set_arrow_state(self, expanded: bool):
        self._arrow.setText(self._EXPANDED_ARROW if expanded else self._COLLAPSED_ARROW)
        self._arrow.setStyleSheet(self._arrow_style(expanded))

    def toggle(self):
        self._expanded = not self._expanded
        self._set_arrow_state(self._expanded)

        self._animation = QPropertyAnimation(self._content, b'maximumHeight')
        self._animation.setDuration(200)
        self._animation.setEasingCurve(QEasingCurve.Type.InOutQuad)

        if self._expanded:
            self._animation.setStartValue(self._content.maximumHeight())
            self._animation.setEndValue(self._content.sizeHint().height())
            self._animation.finished.connect(lambda: self._content.setMaximumHeight(16777215))
        else:
            # Capture the real rendered height so the animation starts from
            # the actual visible size rather than QWIDGETSIZE_MAX.
            actual = self._content.height()
            self._content.setMaximumHeight(actual)
            self._animation.setStartValue(actual)
            self._animation.setEndValue(0)

        self._animation.start()


# ═══════════════════════════════════════════════════════════════════
# NoWheelSpinBox — QSpinBox that ignores mouse wheel events
# ═══════════════════════════════════════════════════════════════════


class NoWheelSpinBox(QSpinBox):
    """QSpinBox that ignores wheel events to prevent accidental value changes."""

    def wheelEvent(self, e):
        e.ignore()


class NoWheelSlider(QSlider):
    """QSlider that ignores wheel events to prevent accidental value changes."""

    def wheelEvent(self, e):
        e.ignore()


# ═══════════════════════════════════════════════════════════════════
# DropdownComboBox — QComboBox with ▼ indicator instead of OS arrow
# ═══════════════════════════════════════════════════════════════════


class DropdownComboBox(QComboBox):
    """QComboBox that paints ▼ as the dropdown indicator and ignores wheel events."""

    def wheelEvent(self, e):
        """Ignore wheel events to prevent accidental value changes."""
        e.ignore()

    def paintEvent(self, e):
        from PyQt6.QtWidgets import QStyle, QStyleOptionComboBox, QStylePainter

        style = self.style()
        if style is None:
            super().paintEvent(e)
            return

        painter = QStylePainter(self)
        opt = QStyleOptionComboBox()
        self.initStyleOption(opt)

        # Draw the full combo box (frame, edit field, and arrow button border)
        painter.drawComplexControl(QStyle.ComplexControl.CC_ComboBox, opt)
        # Draw the selected-item label
        painter.drawControl(QStyle.ControlElement.CE_ComboBoxLabel, opt)

        # Overdraw the default OS arrow indicator with ▼
        arrow_rect = style.subControlRect(
            QStyle.ComplexControl.CC_ComboBox,
            opt,
            QStyle.SubControl.SC_ComboBoxArrow,
            self,
        )
        painter.fillRect(arrow_rect.adjusted(1, 1, -1, -1), self.palette().button())
        painter.setPen(self.palette().buttonText().color())
        f = painter.font()
        f.setPointSize(8)
        painter.setFont(f)
        painter.drawText(arrow_rect, Qt.AlignmentFlag.AlignCenter, '\u25bc')


class CompactBooleanComboBox(QComboBox):
    """A borderless True/False selector that blends into a table cell."""

    def wheelEvent(self, e):
        e.ignore()

    def paintEvent(self, e):
        painter = QPainter(self)
        if self.hasFocus() or self.underMouse():
            painter.fillRect(self.rect(), self.palette().alternateBase())
        painter.setPen(self.palette().text().color())
        painter.drawText(
            self.rect().adjusted(4, 0, -18, 0),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self.currentText(),
        )
        arrow_x = self.width() - 10
        arrow_y = self.height() // 2
        painter.drawLine(arrow_x - 3, arrow_y - 1, arrow_x, arrow_y + 2)
        painter.drawLine(arrow_x, arrow_y + 2, arrow_x + 3, arrow_y - 1)


class FastFlagValueDelegate(QStyledItemDelegate):
    """Create boolean selectors only while their cell is being edited."""

    _BOOLEAN_FLAG_PREFIXES = ('FFlag', 'DFFlag')

    def createEditor(self, parent, option, index):
        name = str(index.sibling(index.row(), 0).data() or '')
        if name.startswith(self._BOOLEAN_FLAG_PREFIXES):
            editor = CompactBooleanComboBox(parent)
            editor.addItems(['True', 'False'])
            editor.activated.connect(
                partial(self._commit_and_close_boolean_editor, editor)
            )
            return editor
        return super().createEditor(parent, option, index)

    def _commit_and_close_boolean_editor(self, editor: QComboBox, _selected_index: int):
        """Finish the table edit as soon as a boolean is picked from its popup."""
        self.commitData.emit(editor)
        self.closeEditor.emit(editor, QAbstractItemDelegate.EndEditHint.NoHint)

    def setEditorData(self, editor, index):
        if isinstance(editor, QComboBox):
            editor.setCurrentText(
                'True' if str(index.data() or '').strip().lower() == 'true' else 'False'
            )
            # A table double-click creates the combo editor but does not pass
            # the click on to the combo itself.  Defer opening the popup until
            # the editor has been installed and shown by the view, otherwise
            # the first double-click only produces the collapsed editor.
            QTimer.singleShot(0, editor.showPopup)
            return
        super().setEditorData(editor, index)

    def setModelData(self, editor, model, index):
        if isinstance(editor, QComboBox):
            model.setData(index, editor.currentText())
            return
        super().setModelData(editor, model, index)
# ═══════════════════════════════════════════════════════════════════
# Fast Flags section widgets
# ═══════════════════════════════════════════════════════════════════


class FFlagBrowserPanel(QWidget):
    """Browse and search live Roblox FastFlags and client FastVariables known to the tracker."""

    _SETTINGS_URL = 'https://clientsettingscdn.roblox.com/v2/settings/application/PCDesktopClient'
    _SETTINGS_APPLICATIONS = (
        'PCDesktopClient',
        'MacDesktopClient',
        'PlayStationClient',
        'XboxClient',
        'iOSApp',
        'UWPApp',
        'AndroidApp',
        'PCStudioApp',
        'MacStudioApp',
        'PCStudioBootstrapper',
        'MacStudioBootstrapper',
        'PCClientBootstrapper',
        'MacClientBootstrapper',
    )
    _SETTINGS_BUCKETS = ('', '/bucket/zcanary', '/bucket/zintegration')
    _TRACKER_VARIABLES_URL = (
        'https://raw.githubusercontent.com/MaximumADHD/Roblox-Client-Tracker/'
        'roblox/FVariables.txt'
    )
    _HISTORICAL_TRACKER_VARIABLES_URL = (
        'https://raw.githubusercontent.com/MaximumADHD/Roblox-Client-Tracker/'
        '03a46e5f35e7aa5d85310189b477caee20b20761/FVariables.txt'
    )
    _BYPASS_CUSTOM_FFLAGS_HEADER = {'X-Wezzystrap-Bypass-Custom-FFlags': '1'}
    _UNPUBLISHED_VALUE = 'No value'
    _CACHE_PATH = APP_CACHE_DIR / 'fflag_browser.json'
    _CACHE_TTL_SECONDS = 60 * 60
    _CACHE_VERSION = 1
    _FAMILIES = (
        'DFFlag',
        'DFInt',
        'DFLog',
        'DFString',
        'DFFloat',
        'FFlag',
        'FInt',
        'FLog',
        'FString',
        'FFloat',
    )

    flags_loaded = pyqtSignal(object)
    load_failed = pyqtSignal(str)
    add_requested = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        # ``None`` means the variable is known to exist in the client, but
        # Roblox has not published a current value through ClientSettings.
        self._flags: dict[str, str | None] = {}
        self._cache_loaded = False
        self._setup_ui()
        self.flags_loaded.connect(self._apply_flags)
        self.load_failed.connect(self._show_load_error)
        self._refresh()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        description = QLabel(
            'Browse FastFlags found across Roblox ClientSettings releases and public client '
            'tracker lists. Entries without a current PC value are added blank.'
        )
        description.setWordWrap(True)
        layout.addWidget(description)

        controls = QHBoxLayout()
        self._search = QLineEdit()
        self._search.setPlaceholderText('Search FastFlag names or current values…')
        self._search.textChanged.connect(self._filter_rows)
        controls.addWidget(self._search, 1)

        self._family_filter = QComboBox()
        self._family_filter.setMinimumWidth(165)
        self._family_filter.currentIndexChanged.connect(self._filter_rows)
        controls.addWidget(self._family_filter)

        self._refresh_button = QPushButton('Refresh')
        self._refresh_button.clicked.connect(lambda: self._refresh(force=True))
        controls.addWidget(self._refresh_button)
        layout.addLayout(controls)

        self._count = QLabel('Retrieving FastFlags…')
        self._count.setStyleSheet('color: #999;')
        layout.addWidget(self._count)

        self._table = QTableWidget(0, 2)
        self._table.setHorizontalHeaderLabels(['Name', 'Current Roblox Value'])
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self._table.verticalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self._table.itemSelectionChanged.connect(self._update_selection_button)
        layout.addWidget(self._table, 1)

        add_row = QHBoxLayout()
        add_row.addStretch()
        self._add_button = QPushButton('Add Selected')
        self._add_button.setObjectName('Primary')
        self._add_button.setEnabled(False)
        self._add_button.clicked.connect(self._add_selected)
        add_row.addWidget(self._add_button)
        layout.addLayout(add_row)

    @classmethod
    def _family_for(cls, name: str) -> str:
        for family in cls._FAMILIES:
            if name.startswith(family):
                return family
        return 'Other'

    @staticmethod
    def _extract_flags(payload: object) -> dict[str, str]:
        """Validate the public ClientSettings response without accepting arbitrary JSON."""
        if not isinstance(payload, dict):
            raise ValueError('Roblox returned an invalid FastFlag response.')
        settings = payload.get('applicationSettings')
        if not isinstance(settings, dict):
            raise ValueError('Roblox returned no application FastFlags.')

        flags: dict[str, str] = {}
        for raw_name, raw_value in settings.items():
            name = str(raw_name).strip()
            if not name or not isinstance(raw_value, str | int | float | bool):
                continue
            flags[name] = (
                'True' if raw_value is True else 'False' if raw_value is False else str(raw_value)
            )
        if not flags:
            raise ValueError('Roblox returned no usable FastFlags.')
        return flags

    @classmethod
    def _extract_tracker_flags(cls, payload: bytes) -> dict[str, None]:
        """Extract known FastVariable names from the public Client Tracker list."""
        try:
            lines = payload.decode('utf-8').splitlines()
        except UnicodeDecodeError as exc:
            raise ValueError('The FastVariable tracker returned invalid text.') from exc

        flags: dict[str, None] = {}
        for line in lines:
            # The tracker currently writes entries as ``[C++] FFlagExample``.
            _, marker, raw_name = line.partition('] ')
            if not marker:
                continue
            name = raw_name.strip()
            if name.startswith(cls._FAMILIES):
                flags[name] = None
        if not flags:
            raise ValueError('The FastVariable tracker returned no usable FastFlags.')
        return flags

    @classmethod
    def _settings_urls(cls) -> tuple[str, ...]:
        """Return the live, canary, and integration endpoints used by the tracker."""
        base_url = 'https://clientsettingscdn.roblox.com/v2/settings/application/'
        urls = [cls._SETTINGS_URL]
        urls.extend(
            f'{base_url}{application}{bucket}'
            for bucket in cls._SETTINGS_BUCKETS
            for application in cls._SETTINGS_APPLICATIONS
            if f'{base_url}{application}{bucket}' != cls._SETTINGS_URL
        )
        return tuple(urls)

    @classmethod
    def _read_cache(cls, *, now: float | None = None) -> dict[str, str | None] | None:
        """Return the recent merged result, ignoring malformed or expired cache files."""
        try:
            cached = json.loads(cls._CACHE_PATH.read_text(encoding='utf-8'))
            if cached.get('version') != cls._CACHE_VERSION:
                return None
            fetched_at = float(cached['fetched_at'])
            age = (time.time() if now is None else now) - fetched_at
            raw_flags = cached['flags']
            if not 0 <= age < cls._CACHE_TTL_SECONDS or not isinstance(raw_flags, dict):
                return None
        except (OSError, ValueError, TypeError, AttributeError, KeyError, json.JSONDecodeError):
            return None

        flags: dict[str, str | None] = {}
        for raw_name, value in raw_flags.items():
            name = raw_name.strip() if isinstance(raw_name, str) else ''
            if name.startswith(cls._FAMILIES) and (value is None or isinstance(value, str)):
                flags[name] = value
        return flags or None

    @classmethod
    def _write_cache(cls, flags: dict[str, str | None], *, now: float | None = None):
        """Atomically persist a successfully resolved union for the next hour."""
        temporary_path = cls._CACHE_PATH.with_name(f'.{cls._CACHE_PATH.name}.tmp')
        try:
            cls._CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            temporary_path.write_text(
                json.dumps(
                    {
                        'version': cls._CACHE_VERSION,
                        'fetched_at': time.time() if now is None else now,
                        'flags': flags,
                    },
                    separators=(',', ':'),
                ),
                encoding='utf-8',
            )
            temporary_path.replace(cls._CACHE_PATH)
        except OSError:
            # The browser remains useful if its optional cache cannot be written.
            pass
        finally:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass

    def _refresh(self, force: bool = False):
        if self._refresh_button.isEnabled() is False:
            return
        if not force:
            cached_flags = self._read_cache()
            if cached_flags is not None:
                self._cache_loaded = True
                self.flags_loaded.emit(cached_flags)
                return

        self._cache_loaded = False
        self._refresh_button.setEnabled(False)
        self._count.setText('Retrieving FastFlags…')
        self._count.setStyleSheet('color: #999;')
        threading.Thread(target=self._fetch_flags, daemon=True).start()

    def _fetch_flags(self):
        try:
            # Tell Wezzystrap's ClientSettings interceptor to pass this browser
            # request through. Active custom flags must not look like values
            # published by Roblox.
            flags: dict[str, str | None] = {}
            settings_urls = self._settings_urls()
            with ThreadPoolExecutor(max_workers=8) as executor:
                futures = {
                    executor.submit(
                        http_get,
                        url,
                        20,
                        self._BYPASS_CUSTOM_FFLAGS_HEADER,
                    ): url
                    for url in settings_urls
                }
                for future in as_completed(futures):
                    url = futures[future]
                    try:
                        settings = self._extract_flags(json.loads(future.result()))
                    except (OSError, ValueError, json.JSONDecodeError):
                        # Some platform/channel combinations are intentionally
                        # unavailable. The remaining published endpoints are
                        # still useful to the browser.
                        continue
                    if url == self._SETTINGS_URL:
                        flags.update(settings)
                    else:
                        flags.update({name: None for name in settings if name not in flags})

            for tracker_url in (
                self._TRACKER_VARIABLES_URL,
                self._HISTORICAL_TRACKER_VARIABLES_URL,
            ):
                try:
                    tracker_flags = self._extract_tracker_flags(http_get(tracker_url, timeout=20))
                except (OSError, ValueError):
                    # A tracker snapshot should add names when available, but a
                    # temporary GitHub failure must not hide published values.
                    continue
                flags.update({name: value for name, value in tracker_flags.items() if name not in flags})

            if not flags:
                raise ValueError('No configured FastFlag source returned usable data.')
            self._write_cache(flags)
            self.flags_loaded.emit(flags)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            self.load_failed.emit(f'Could not retrieve Roblox FastFlags: {exc}')

    def _apply_flags(self, flags: dict[str, str | None]):
        self._flags = dict(sorted(flags.items(), key=lambda item: item[0].casefold()))
        current_family = self._family_filter.currentData()
        family_counts: dict[str, int] = {}
        for name in self._flags:
            family = self._family_for(name)
            family_counts[family] = family_counts.get(family, 0) + 1

        self._family_filter.blockSignals(True)
        self._family_filter.clear()
        self._family_filter.addItem('All FastFlags', '')
        for family in sorted(family_counts):
            self._family_filter.addItem(f'{family} ({family_counts[family]:,})', family)
        previous_index = self._family_filter.findData(current_family)
        self._family_filter.setCurrentIndex(max(0, previous_index))
        self._family_filter.blockSignals(False)
        self._refresh_button.setEnabled(True)
        self._populate_table()
        self._filter_rows()

    def _show_load_error(self, message: str):
        self._refresh_button.setEnabled(True)
        self._count.setText(message)
        self._count.setStyleSheet('color: #ef8f8f;')

    def _filter_rows(self, *_args):
        query = self._search.text().strip().casefold()
        family = self._family_filter.currentData() or ''
        visible_count = 0
        self._table.setUpdatesEnabled(False)
        try:
            for row, (name, value) in enumerate(self._flags.items()):
                display_value = value if value is not None else self._UNPUBLISHED_VALUE
                matches = (not family or self._family_for(name) == family) and (
                    not query or query in name.casefold() or query in display_value.casefold()
                )
                self._table.setRowHidden(row, not matches)
                visible_count += matches
        finally:
            self._table.setUpdatesEnabled(True)

        if self._flags:
            no_pc_value_count = sum(value is None for value in self._flags.values())
            source_detail = (
                f' • {no_pc_value_count:,} without a current PC value'
                if no_pc_value_count
                else ' retrieved from Roblox'
            )
            cache_detail = ' • cached' if self._cache_loaded else ''
            self._count.setText(
                f'Showing {visible_count:,} FastFlags • {len(self._flags):,}'
                f'{source_detail}{cache_detail}'
            )
            self._count.setStyleSheet('color: #999;')
        self._update_selection_button()

    def _populate_table(self):
        """Populate once per download; search and filters only hide existing rows."""
        self._table.setUpdatesEnabled(False)
        self._table.blockSignals(True)
        try:
            self._table.setRowCount(len(self._flags))
            for row, (name, value) in enumerate(self._flags.items()):
                name_item = QTableWidgetItem(name)
                name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                name_item.setToolTip(name)
                self._table.setItem(row, 0, name_item)
                value_item = QTableWidgetItem(
                    value if value is not None else self._UNPUBLISHED_VALUE
                )
                value_item.setFlags(value_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self._table.setItem(row, 1, value_item)
        finally:
            self._table.blockSignals(False)
            self._table.setUpdatesEnabled(True)

    def _selected_names(self) -> list[str]:
        return [
            self._table.item(row, 0).text()
            for row in sorted({index.row() for index in self._table.selectedIndexes()})
            if self._table.item(row, 0) is not None
        ]

    def _update_selection_button(self):
        selected_count = len(self._selected_names())
        self._add_button.setText(
            f'Add Selected ({selected_count})' if selected_count else 'Add Selected'
        )
        self._add_button.setEnabled(selected_count > 0)

    def _add_selected(self):
        selected_flags = {
            name: value if value is not None else ''
            for name in self._selected_names()
            for value in (self._flags.get(name),)
            if name in self._flags
        }
        if selected_flags:
            self.add_requested.emit(selected_flags)


class FFlagBrowserDialog(QDialog):
    """Modal picker: browse/search live FastFlags and add a selection into the FastFlag editor."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Browse Roblox FastFlags')
        self.setMinimumSize(820, 580)
        self.selected_flags: dict[str, str] = {}

        layout = QVBoxLayout(self)
        self._panel = FFlagBrowserPanel(self)
        self._panel.add_requested.connect(self._on_add_requested)
        layout.addWidget(self._panel)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_add_requested(self, flags: dict[str, str]):
        self.selected_flags = flags
        self.accept()


class FFlagBrowserTab(QWidget):
    """Standalone Search/Browse FastFlags page — additions apply directly to the custom flags."""

    def __init__(self, config_manager=None, proxy_master=None, parent=None):
        super().__init__(parent)
        self._config = config_manager
        self._proxy_master = proxy_master

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        self._status = QLabel('Search or browse FastFlags published by Roblox and add them below.')
        self._status.setWordWrap(True)
        self._status.setStyleSheet('color: #999;')
        layout.addWidget(self._status)

        self._panel = FFlagBrowserPanel(self)
        self._panel.add_requested.connect(self._on_add_requested)
        layout.addWidget(self._panel, 1)

    def _on_add_requested(self, flags: dict[str, str]):
        if self._config is None:
            return
        merged = dict(getattr(self._config, 'custom_fflags', {}) or {})
        merged.update(flags)
        self._config.custom_fflags = merged
        if self._proxy_master is not None:
            try:
                self._proxy_master.refresh_custom_fflag_interception()
            except Exception as exc:
                log_buffer.log('CustomFFlags', f'Could not refresh proxy interception: {exc}')
        self._status.setText(
            f'Added {len(flags)} FastFlag(s) to your custom FastFlags — already active.'
        )
        self._status.setStyleSheet('color: #67c587;')


class CustomFFlagEditor(QWidget):
    """Fishstrap-style name/value editor backed by Wezzystrap's proxy settings."""

    _BOOLEAN_FLAG_PREFIXES = ('FFlag', 'DFFlag')
    _MAX_VISIBLE_ROWS = 15

    def __init__(self, config_manager=None, proxy_master=None, parent=None):
        super().__init__(parent)
        self._config = config_manager
        self._proxy_master = proxy_master
        self._loading = False
        self._sort_column: int | None = 0
        self._sort_ascending = True
        self._setup_ui()
        self._load_flags()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        risk_note = (
            'Non-Roblox-allowed FastFlags are bannable — use entirely at your own risk.'
        )
        if sys.platform.startswith('linux'):
            risk_note += (
                '\n\nLinux / Sober: custom FastFlags first apply ~2 minutes after Sober '
                'starts; live editing becomes active ~4 minutes after startup, every time '
                'Sober is opened.'
            )

        if self._config is not None:
            self._config.custom_fflags_enabled = True

        self._status = QLabel()
        self._status.setWordWrap(True)
        self._status.setToolTip(risk_note)
        layout.addWidget(self._status)

        self._search = QLineEdit()
        self._search.setPlaceholderText('Search custom FastFlags…')
        self._search.textChanged.connect(self._filter_rows)
        layout.addWidget(self._search)

        self._table = QTableWidget(0, 2)
        self._table.setHorizontalHeaderLabels(['Name', 'Value'])
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionsClickable(True)
        header.setSortIndicatorShown(True)
        header.setSortIndicator(0, Qt.SortOrder.AscendingOrder)
        header.sectionClicked.connect(self._sort_rows)
        self._table.setColumnWidth(0, 300)
        self._table.verticalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        self._table.verticalHeader().setDefaultSectionSize(30)
        self._table.verticalHeader().setFixedWidth(28)
        self._table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._table.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self._table.setAlternatingRowColors(False)
        self._table.setShowGrid(False)
        self._table.setMinimumHeight(220)
        self._table.setItemDelegateForColumn(1, FastFlagValueDelegate(self._table))
        self._table.cellChanged.connect(self._on_cell_changed)
        layout.addWidget(self._table)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        browse_button = QPushButton('Browse FastFlags…')
        browse_button.setToolTip('Browse and add FastFlags currently published by Roblox.')
        browse_button.clicked.connect(self._browse_fflags)
        buttons.addWidget(browse_button)

        add_button = QPushButton('Add New…')
        add_button.setObjectName('Primary')
        add_button.clicked.connect(self._add_flag)
        buttons.addWidget(add_button)

        buttons.addSpacing(8)

        import_button = QPushButton('Import JSON…')
        import_button.clicked.connect(self._import_file)
        buttons.addWidget(import_button)

        export_button = QPushButton('Export JSON…')
        export_button.clicked.connect(self._export_json)
        buttons.addWidget(export_button)

        buttons.addStretch()

        delete_button = QPushButton('Delete Selected')
        delete_button.setObjectName('Danger')
        delete_button.clicked.connect(self._delete_selected)
        buttons.addWidget(delete_button)

        delete_all_button = QPushButton('Delete All')
        delete_all_button.setObjectName('Danger')
        delete_all_button.clicked.connect(self._delete_all)
        buttons.addWidget(delete_all_button)

        buttons.addSpacing(8)

        self._apply_button = QPushButton('Apply')
        self._apply_button.setObjectName('Primary')
        self._apply_button.setEnabled(False)
        self._apply_button.clicked.connect(self._apply_changes)
        buttons.addWidget(self._apply_button)
        layout.addLayout(buttons)

        self._dirty = False

        if self._config is None or self._proxy_master is None:
            self._status.setText('The Wezzystrap proxy must be available to enable custom FastFlags.')
        else:
            self._update_status()

    def _load_flags(self):
        flags = dict(getattr(self._config, 'custom_fflags', {}) or {}) if self._config else {}
        self._replace_table_rows(sorted(flags.items(), key=lambda item: item[0].lower()))
        self._filter_rows(self._search.text())
        self._mark_clean()

    def _replace_table_rows(self, rows: list[tuple[str, str]]):
        """Bulk-load rows without constructing a widget for every boolean value."""
        self._loading = True
        self._table.setUpdatesEnabled(False)
        self._table.blockSignals(True)
        try:
            self._table.setRowCount(len(rows))
            for row, (name, value) in enumerate(rows):
                name_item = QTableWidgetItem(name)
                name_item.setToolTip(name)
                self._table.setItem(row, 0, name_item)
                self._set_value_editor(row, name, str(value))
        finally:
            self._table.blockSignals(False)
            self._table.setUpdatesEnabled(True)
            self._loading = False

    def _flags_from_table(self) -> dict[str, str]:
        flags: dict[str, str] = {}
        for row in range(self._table.rowCount()):
            name_item = self._table.item(row, 0)
            name = name_item.text().strip() if name_item else ''
            if name:
                flags[name] = self._value_from_row(row)
        return flags

    @classmethod
    def _is_boolean_flag(cls, name: str) -> bool:
        return name.startswith(cls._BOOLEAN_FLAG_PREFIXES)

    def _value_from_row(self, row: int) -> str:
        value_item = self._table.item(row, 1)
        return value_item.text() if value_item else ''

    def _set_value_editor(self, row: int, name: str, value: str):
        """Store a lightweight value item; the boolean selector is created only when editing."""
        was_loading = self._loading
        self._loading = True
        try:
            value_item = self._table.item(row, 1)
            normalized_value = (
                'True' if str(value).strip().lower() == 'true' else 'False'
                if self._is_boolean_flag(name)
                else str(value)
            )
            if value_item is None:
                self._table.setItem(row, 1, QTableWidgetItem(normalized_value))
            else:
                value_item.setText(normalized_value)
        finally:
            self._loading = was_loading

    def _on_cell_changed(self, row: int, column: int):
        if self._loading:
            return
        if column == 0:
            name_item = self._table.item(row, 0)
            if name_item is not None:
                name_item.setToolTip(name_item.text())
            self._set_value_editor(
                row,
                name_item.text() if name_item else '',
                self._value_from_row(row),
            )
        self._mark_dirty()
        self._filter_rows(self._search.text())

    def _apply_changes(self, *_args):
        if self._config is None:
            return
        self._config.custom_fflags = self._flags_from_table()
        self._refresh_proxy_hosts()
        self._mark_clean()

    def _mark_dirty(self):
        self._dirty = True
        self._apply_button.setEnabled(True)
        self._update_status()

    def _mark_clean(self):
        self._dirty = False
        self._apply_button.setEnabled(False)
        self._update_status()

    def _update_status(self):
        if not hasattr(self, '_status'):
            return
        count = len(self._flags_from_table()) if hasattr(self, '_table') else 0
        if getattr(self, '_dirty', False):
            self._status.setText(
                f'Unapplied changes — {count} custom FastFlag(s) staged. Click Apply to activate.'
            )
            self._status.setStyleSheet('color: #e0b34d;')
        else:
            self._status.setText(
                f'Active — {count} saved custom FastFlag(s) will override Roblox ClientSettings.'
            )
            self._status.setStyleSheet('color: #67c587;')

    def _refresh_proxy_hosts(self):
        if self._proxy_master is None:
            return
        try:
            self._proxy_master.refresh_custom_fflag_interception()
        except Exception as exc:
            log_buffer.log('CustomFFlags', f'Could not refresh proxy interception: {exc}')

    def _add_flag(self):
        dialog = QDialog(self)
        dialog.setWindowTitle('Add Custom FastFlag')
        dialog.setMinimumWidth(620)
        form = QFormLayout(dialog)
        name_edit = QLineEdit()
        name_edit.setMinimumWidth(500)
        value_edit = QLineEdit()
        value_edit.setMinimumWidth(500)
        value_combo = CompactBooleanComboBox()
        value_combo.addItems(['True', 'False'])
        value_stack = QStackedWidget()
        value_stack.addWidget(value_edit)
        value_stack.addWidget(value_combo)
        form.addRow('Name', name_edit)
        form.addRow('Value', value_stack)

        def update_add_value_editor(name: str):
            value_stack.setCurrentWidget(
                value_combo if self._is_boolean_flag(name.strip()) else value_edit
            )

        name_edit.textChanged.connect(update_add_value_editor)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        name_edit.setFocus()
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        name = name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, 'Invalid FastFlag', 'FastFlag name cannot be empty.')
            return
        flags = self._flags_from_table()
        flags[name] = (
            value_combo.currentText()
            if self._is_boolean_flag(name)
            else value_edit.text()
        )
        self._set_flags(flags)

    def _browse_fflags(self):
        dialog = FFlagBrowserDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted or not dialog.selected_flags:
            return
        flags = self._flags_from_table()
        flags.update(dialog.selected_flags)
        self._set_flags(flags)

    def _set_flags(self, flags: dict):
        if self._config is None:
            return
        self._replace_table_rows(sorted(flags.items(), key=lambda item: item[0].lower()))
        self._filter_rows(self._search.text())
        self._mark_dirty()

    def _import_mapping(self, payload):
        from ..proxy.addons.custom_fflags import normalize_custom_fflags

        if not isinstance(payload, dict):
            raise ValueError('The JSON root must be an object of FastFlag name/value pairs.')
        normalized = normalize_custom_fflags(payload)
        if len(normalized) != len(payload):
            raise ValueError('Every FastFlag value must be a string, number, or boolean.')
        merged = self._flags_from_table()
        merged.update(normalized)
        self._set_flags(merged)

    def _import_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, 'Import Custom FastFlags', '', 'JSON Files (*.json);;All Files (*)'
        )
        if not path:
            return
        try:
            self._import_mapping(json.loads(Path(path).read_text(encoding='utf-8')))
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            QMessageBox.warning(self, 'Could Not Import FastFlags', str(exc))

    def _export_json(self):
        path, _ = QFileDialog.getSaveFileName(
            self, 'Export Custom FastFlags', 'ClientAppSettings.json', 'JSON Files (*.json)'
        )
        if not path:
            return
        try:
            Path(path).write_text(self._json_text(), encoding='utf-8')
        except OSError as exc:
            QMessageBox.warning(self, 'Could Not Export FastFlags', str(exc))

    def _json_text(self) -> str:
        return json.dumps(self._flags_from_table(), indent=2, ensure_ascii=False)

    def _sort_rows(self, column: int):
        if self._sort_column == column:
            self._sort_ascending = not self._sort_ascending
        else:
            self._sort_column = column
            self._sort_ascending = True

        rows = [
            (
                self._table.item(row, 0).text() if self._table.item(row, 0) else '',
                self._value_from_row(row),
            )
            for row in range(self._table.rowCount())
        ]
        def sort_value(entry: tuple[str, str]) -> str:
            return entry[0] if column == 0 else entry[1]

        rows.sort(
            key=lambda entry: (sort_value(entry).casefold(), entry[0].casefold(), entry[1].casefold()),
            reverse=not self._sort_ascending,
        )

        self._replace_table_rows(rows)

        self._table.horizontalHeader().setSortIndicator(
            column,
            Qt.SortOrder.AscendingOrder
            if self._sort_ascending
            else Qt.SortOrder.DescendingOrder,
        )
        self._filter_rows(self._search.text())

    def _delete_selected(self):
        rows = sorted({index.row() for index in self._table.selectedIndexes()}, reverse=True)
        if not rows:
            return
        self._replace_table_rows(
            [
                (self._table.item(row, 0).text(), self._value_from_row(row))
                for row in range(self._table.rowCount())
                if row not in rows
            ]
        )
        self._mark_dirty()
        self._filter_rows(self._search.text())

    def _delete_all(self):
        if self._table.rowCount() == 0:
            return
        if QMessageBox.question(
            self,
            'Delete All Custom FastFlags',
            f'Delete all {self._table.rowCount()} custom FastFlag(s)?',
        ) != QMessageBox.StandardButton.Yes:
            return
        self._replace_table_rows([])
        self._mark_dirty()
        self._filter_rows(self._search.text())

    def _filter_rows(self, text: str):
        query = str(text or '').strip().lower()
        visible_count = 0
        for row in range(self._table.rowCount()):
            name = self._table.item(row, 0)
            name_text = name.text() if name else ''
            value_text = self._value_from_row(row)
            matches = (
                not query or query in name_text.lower() or query in value_text.lower()
            )
            self._table.setRowHidden(row, not matches)
            visible_count += matches
        self._resize_table_to_contents(visible_count)

    def _resize_table_to_contents(self, visible_count: int):
        """Grow with the flag list up to a cap, then let the table itself scroll."""
        header_height = self._table.horizontalHeader().height()
        row_height = self._table.verticalHeader().defaultSectionSize() * min(
            visible_count, self._MAX_VISIBLE_ROWS
        )
        content_height = header_height + row_height + (self._table.frameWidth() * 2)
        self._table.setFixedHeight(max(180, content_height))


# ═══════════════════════════════════════════════════════════════════════════
# ModificationsTab — the top-level tab widget
# ═══════════════════════════════════════════════════════════════════════════


class ModificationsTab(QWidget):
    """The Modifications tab, added to the dashboard's QTabWidget.

    Only hosts the custom FastFlag editor — the legacy file-replacement
    modification system was removed.
    """

    def __init__(
        self,
        roblox_monitor=None,
        config_manager=None,
        proxy_master=None,
        parent=None,
    ):
        super().__init__(parent)
        self._roblox_monitor = roblox_monitor
        self._config_manager = config_manager
        self._proxy_master = proxy_master

        self._setup_ui()

    def _setup_ui(self):
        outer = QVBoxLayout()
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        # Explicitly paint with the AlternateBase palette colour (the same
        # grey used by QTreeWidget / QGroupBox content elsewhere in the app).
        # Without this, Fusion paints through to Window (#202020).
        container.setObjectName('_WezzystrapModContainer')
        self._mod_container = container
        self._container_layout = QVBoxLayout()
        self._container_layout.setSpacing(10)
        self._container_layout.setContentsMargins(10, 10, 10, 10)

        self._custom_fflag_editor = CustomFFlagEditor(
            self._config_manager,
            self._proxy_master,
            self,
        )
        self._container_layout.addWidget(self._custom_fflag_editor)
        self._container_layout.addStretch()

        container.setLayout(self._container_layout)
        scroll.setWidget(container)
        outer.addWidget(scroll)
        self.setLayout(outer)
        self._update_container_bg()

    def changeEvent(self, a0: QEvent | None):
        super().changeEvent(a0)
        if a0 is not None and a0.type() == QEvent.Type.PaletteChange:
            self._update_container_bg()

    def _update_container_bg(self):
        """Keep the modifications container background consistent across themes.

        On the explicit Dark theme AlternateBase (64,64,64) is lighter than
        Window (32,32,32), giving a subtle card effect.  On the System theme
        with Windows dark mode the OS palette can make AlternateBase darker
        than Window, which looks wrong.  When that happens we force the same
        card colour the Dark theme uses.
        """
        pal = self.palette()
        win_light = pal.window().color().lightness()
        alt_light = pal.alternateBase().color().lightness()
        if win_light < 128 and alt_light <= win_light:
            # System dark mode: alternate-base is no lighter than window —
            # force the same card colour as the explicit dark theme.
            bg = 'background-color: rgb(64, 64, 64);'
        else:
            bg = 'background-color: palette(alternate-base);'
        self._mod_container.setStyleSheet(f'QWidget#_WezzystrapModContainer {{ {bg} }}')

