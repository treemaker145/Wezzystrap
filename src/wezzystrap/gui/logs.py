"""Logs viewer — a reusable panel plus a standalone window wrapper around it."""

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor, QKeySequence, QShortcut, QTextCharFormat, QTextCursor
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..utils import LOGS_DIR, get_icon_path, log_buffer, open_folder


class LogsPanel(QWidget):
    """Live-updating log viewer widget, usable standalone or embedded in a tab."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._last_count = 0
        self._setup_ui()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._update_logs)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.text_edit = QTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setFont(self._get_monospace_font())
        layout.addWidget(self.text_edit)

        bottom = QHBoxLayout()
        bottom.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        copy_btn = QPushButton('Copy All')
        copy_btn.clicked.connect(self._copy_all)
        bottom.addWidget(copy_btn)

        bottom.addSpacing(6)

        open_folder_btn = QPushButton('Open Log Folder')
        open_folder_btn.clicked.connect(lambda: open_folder(LOGS_DIR))
        bottom.addWidget(open_folder_btn)

        bottom.addSpacing(6)

        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText('Search…')
        self._search_input.setClearButtonEnabled(True)
        self._search_input.textChanged.connect(self._on_search)
        bottom.addWidget(self._search_input, 1)

        layout.addLayout(bottom)

        # Ctrl+F focuses the search bar
        shortcut = QShortcut(QKeySequence('Ctrl+F'), self)
        shortcut.activated.connect(self._focus_search)

        # Escape clears + unfocuses search
        esc = QShortcut(QKeySequence('Escape'), self._search_input)
        esc.activated.connect(self._clear_search)

    def _get_monospace_font(self):
        from PyQt6.QtGui import QFontDatabase

        font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        font.setPointSize(10)
        return font

    def _focus_search(self):
        self._search_input.setFocus()
        self._search_input.selectAll()

    def _clear_search(self):
        self._search_input.clear()
        self.text_edit.setFocus()

    def _on_search(self, text: str):
        """Highlight all occurrences of the search text."""
        extra_selections = []

        if text:
            highlight_fmt = QTextCharFormat()
            highlight_fmt.setBackground(QColor('#f5c518'))
            highlight_fmt.setForeground(QColor('#000000'))

            doc = self.text_edit.document()
            cursor = doc.find(text)
            first_cursor = None
            while not cursor.isNull():
                if first_cursor is None:
                    first_cursor = cursor
                sel = QTextEdit.ExtraSelection()
                sel.format = highlight_fmt
                sel.cursor = cursor
                extra_selections.append(sel)
                cursor = doc.find(text, cursor)

            if first_cursor:
                self.text_edit.setTextCursor(first_cursor)
                self.text_edit.ensureCursorVisible()

        self.text_edit.setExtraSelections(extra_selections)

    def _update_logs(self):
        logs = log_buffer.get_all()
        count = len(logs)
        if count != self._last_count:
            scrollbar = self.text_edit.verticalScrollBar()
            was_at_bottom = scrollbar.value() >= scrollbar.maximum() - 4

            new_text = '\n'.join(logs[self._last_count :])
            prefix = '\n' if self._last_count > 0 else ''

            cursor = QTextCursor(self.text_edit.document())
            cursor.movePosition(QTextCursor.MoveOperation.End)
            cursor.insertText(prefix + new_text)

            self._last_count = count

            if was_at_bottom:
                scrollbar.setValue(scrollbar.maximum())

            # Re-apply search highlights if a search is active
            if self._search_input.text():
                self._on_search(self._search_input.text())

    def _copy_all(self):
        QApplication.clipboard().setText(self.text_edit.toPlainText())

    def showEvent(self, a0):
        if not self.timer.isActive():
            self.timer.start(250)
        self._update_logs()
        super().showEvent(a0)

    def hideEvent(self, a0):
        self.timer.stop()
        super().hideEvent(a0)


class LogsWindow(QDialog):
    """Standalone logs viewer window."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle('Logs')
        self.resize(600, 400)
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.WindowMinimizeButtonHint
            | Qt.WindowType.WindowMaximizeButtonHint
            | Qt.WindowType.WindowCloseButtonHint
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        self.panel = LogsPanel(self)
        layout.addWidget(self.panel)

        self._set_icon()

    def _set_icon(self):
        if icon_path := get_icon_path():
            from PyQt6.QtGui import QIcon

            self.setWindowIcon(QIcon(str(icon_path)))
