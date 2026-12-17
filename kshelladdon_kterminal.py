import os
import pty
import signal
import pyte
import fcntl
import termios
import struct
import codecs
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QTextEdit, QApplication, QMenu
from PyQt6.QtGui import QAction
from PyQt6.QtCore import Qt, QTimer, QSocketNotifier
from PyQt6.QtGui import QTextCursor, QFont, QColor, QTextCharFormat
from AppKit import NSUserDefaults

class TerminalTab(QWidget):
    def __init__(self, parent):
        super().__init__()
        self.parent = parent
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        self.display = QTextEdit()
        self.display.setReadOnly(True)
        self.display.setUndoRedoEnabled(False)
        self.display.setFrameStyle(0)
        self.display.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.display.setStyleSheet("background: transparent; padding: 15px;")
        f = QFont("Menlo", 13)
        f.setFixedPitch(True)
        f.setStyleHint(QFont.StyleHint.Monospace)
        self.display.setFont(f)
        self.display.setLineWrapMode(QTextEdit.LineWrapMode.NoWrap)
        self.display.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.display.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.display.customContextMenuRequested.connect(self.show_context_menu)
        layout.addWidget(self.display)
        
        self.rows, self.cols = 24, 80
        self.screen = pyte.HistoryScreen(self.cols, self.rows, history=1000)
        self.stream = pyte.Stream(self.screen)
        self.decoder = codecs.getincrementaldecoder("utf-8")(errors="ignore")
        
        self.pid = None
        self.master_fd = None
        self.notifier = None
            
        self.render_timer = QTimer(self)
        self.render_timer.setSingleShot(True)
        self.render_timer.timeout.connect(self.update_display)
            
        self.display.keyPressEvent = self.handle_keys

    def ensure_pty(self):
        if self.pid is not None:
            return
        self.pid, self.master_fd = pty.fork()
        if self.pid == 0:
            os.environ["TERM"] = "xterm-256color"
            os.environ["LANG"] = "en_US.UTF-8"
            os.execv("/bin/zsh", ["/bin/zsh", "-i"])
        else:
            fl = fcntl.fcntl(self.master_fd, fcntl.F_GETFL)
            fcntl.fcntl(self.master_fd, fcntl.F_SETFL, fl | os.O_NONBLOCK)
            size = struct.pack("HHHH", self.rows, self.cols, 0, 0)
            fcntl.ioctl(self.master_fd, termios.TIOCSWINSZ, size)
            
            self.notifier = QSocketNotifier(self.master_fd, QSocketNotifier.Type.Read)
            self.notifier.activated.connect(self.read_from_pty)

    def showEvent(self, event):
        self.ensure_pty()
        super().showEvent(event)
        QTimer.singleShot(0, self.display.setFocus)

    def read_from_pty(self):
        try:
            raw_data = os.read(self.master_fd, 4096)
            if raw_data:
                self.stream.feed(self.decoder.decode(raw_data))
                if not self.render_timer.isActive():
                    # shell spams output like crazy, throttle render to 60fps to prevent Qt from freezing gui
                    self.render_timer.start(16)
        except: 
            pass

    def _get_color(self, name, is_dark, is_bg=False):
        if name == "default":
            return "transparent" if is_bg else ("#ffffff" if is_dark else "#000000")
            
        palette = {
            "black": "#2e3436" if is_dark else "#000000",
            "red": "#cc0000",
            "green": "#4e9a06",
            "brown": "#c4a000",
            "blue": "#3465a4",
            "magenta": "#75507b",
            "cyan": "#06989a",
            "white": "#d3d7cf" if is_dark else "#aaaaaa",
            "brightblack": "#555753",
            "brightred": "#ef2929",
            "brightgreen": "#8ae234",
            "brightbrown": "#fce94f",
            "brightblue": "#729fcf",
            "brightmagenta": "#ad7fa8",
            "brightcyan": "#34e2e2",
            "brightwhite": "#eeeeec" if is_dark else "#ffffff",
        }
        if name in palette: return palette[name]
        if str(name).startswith("#") or len(str(name)) == 6: 
            return str(name) if str(name).startswith("#") else f"#{name}"
        return "#ffffff" if is_dark else "#000000"

    def _build_html_line(self, pyte_line_dict, is_dark, cursor_x=None):
        if not pyte_line_dict: return ""
        
        width = max(pyte_line_dict.keys()) + 1 if pyte_line_dict.keys() else 0
        html = ""
        current_span = None
        
        for i in range(width):
            char = pyte_line_dict.get(i)
            data = char.data if char else " "
            
            fg = char.fg if char else "default"
            bg = char.bg if char else "default"
            bold = char.bold if char else False
            italics = char.italics if char else False
            
            if cursor_x is not None and i == cursor_x:
                old_fg = fg
                fg = bg if bg != "default" else ("white" if is_dark else "black")
                bg = old_fg if old_fg != "default" else ("black" if is_dark else "white")
            
            span_style = f"color: {self._get_color(fg, is_dark)}; background: {self._get_color(bg, is_dark, is_bg=True)};"
            if bold: span_style += " font-weight: bold;"
            if italics: span_style += " font-style: italic;"
            
            if data == "<": data = "&lt;"
            elif data == ">": data = "&gt;"
            elif data == "&": data = "&amp;"
            
            if span_style != current_span:
                if current_span is not None:
                    html += "</span>"
                html += f"<span style='{span_style}'>"
                current_span = span_style
                
            html += data
            
        if current_span is not None:
            html += "</span>"
            
        return html

    def update_display(self):
        defaults = NSUserDefaults.standardUserDefaults()
        is_dark = defaults.stringForKey_("AppleInterfaceStyle") == "Dark" if defaults else True
        
        history_lines = []
        for line in self.screen.history.top:
            history_lines.append(self._build_html_line(line, is_dark))
            
        current_lines = []
        for y in range(self.screen.lines):
            cursor_x = self.screen.cursor.x if self.screen.cursor.y == y else None
            current_lines.append(self._build_html_line(self.screen.buffer[y], is_dark, cursor_x))
            
        visible_lines = (history_lines + current_lines)[-1000:]
        
        self.display.blockSignals(True)
        old_cursor = self.display.textCursor()
        has_selection = old_cursor.hasSelection()
        selection_start = old_cursor.selectionStart()
        selection_end = old_cursor.selectionEnd()
        
        vbar = self.display.verticalScrollBar()
        was_at_bottom = vbar.value() >= vbar.maximum() - 25
        old_scroll = vbar.value()
        
        full_html = "<pre style=\"white-space: pre; margin: 0;\">" + "\n".join(visible_lines) + "</pre>"
        self.display.setHtml(full_html)
        
        if has_selection:
            new_cursor = self.display.textCursor()
            new_cursor.setPosition(selection_start)
            new_cursor.setPosition(selection_end, QTextCursor.MoveMode.KeepAnchor)
            self.display.setTextCursor(new_cursor)
            vbar.setValue(old_scroll)
        elif was_at_bottom:
            self.display.moveCursor(QTextCursor.MoveOperation.End)
            vbar.setValue(vbar.maximum())
        else:
            vbar.setValue(old_scroll)
            
        self.display.blockSignals(False)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        
        metrics = self.display.fontMetrics()
        char_width = metrics.horizontalAdvance("M")
        char_height = metrics.lineSpacing()
        
        if char_width == 0 or char_height == 0:
            return
            
        cols = max(10, (self.width() - 30) // char_width)
        rows = max(5, (self.height() - 30) // char_height)
        
        if cols != self.cols or rows != self.rows:
            self.cols = cols
            self.rows = rows
            self.screen.resize(self.rows, self.cols)
            
            if hasattr(self, 'master_fd') and self.master_fd:
                try:
                    size = struct.pack("HHHH", self.rows, self.cols, 0, 0)
                    fcntl.ioctl(self.master_fd, termios.TIOCSWINSZ, size)
                except:
                    pass

    def show_context_menu(self, pos):
        menu = QMenu()
        menu.setWindowFlags(menu.windowFlags() | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
        menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        defaults = NSUserDefaults.standardUserDefaults()
        is_dark = defaults.stringForKey_("AppleInterfaceStyle") == "Dark" if defaults else True
        text = "#ffffff" if is_dark else "#000000"
        sub_text = "rgba(255, 255, 255, 120)" if is_dark else "rgba(0, 0, 0, 120)"
        border = "rgba(255, 255, 255, 30)" if is_dark else "rgba(0, 0, 0, 30)"
        item_hover = "rgba(255, 255, 255, 20)" if is_dark else "rgba(0, 0, 0, 10)"

        menu.setStyleSheet(f"""
        QMenu {{
            background-color: transparent;
            color: {text};
            border: 1px solid {border};
            border-radius: 8px;
            padding: 5px;
            font-family: 'Menlo';
        }}
        QMenu::item {{
            padding: 6px 25px 6px 20px;
            background-color: transparent;
            color: {text};
            border-radius: 4px;
            font-family: 'Menlo';
        }}
        QMenu::item:selected {{
            background-color: {item_hover};
        }}
        QMenu::item:disabled {{
            color: {sub_text};
        }}
        QMenu::separator {{
            height: 1px;
            background: {border};
            margin: 4px 10px;
        }}
        """)

        copy_action = QAction("copy", self)
        copy_action.setShortcut("Cmd+C")
        if not self.display.textCursor().hasSelection():
            copy_action.setEnabled(False)

        paste_action = QAction("paste", self)
        paste_action.setShortcut("Cmd+V")
        if not QApplication.clipboard().text():
            paste_action.setEnabled(False)

        menu.addAction(copy_action)
        menu.addAction(paste_action)

        action = menu.exec(self.display.mapToGlobal(pos))
        if action == copy_action:
            text = self.display.textCursor().selectedText().replace('\u2029', '\n')
            QApplication.clipboard().setText(text)
        elif action == paste_action:
            self.ensure_pty()
            if self.master_fd:
                os.write(self.master_fd, QApplication.clipboard().text().encode('utf-8'))

    def handle_keys(self, event):
        self.ensure_pty()
        if not self.master_fd:
            return
        key, mod = event.key(), event.modifiers()
        
        if mod & Qt.KeyboardModifier.ControlModifier:
            if key == Qt.Key.Key_C and self.display.textCursor().hasSelection():
                text = self.display.textCursor().selectedText().replace('\u2029', '\n')
                QApplication.clipboard().setText(text)
                return
            elif key == Qt.Key.Key_V:
                os.write(self.master_fd, QApplication.clipboard().text().encode('utf-8'))
                return
                
        if mod & Qt.KeyboardModifier.MetaModifier and 65 <= key <= 90:
            os.write(self.master_fd, bytes([key - 64]))
            return
            
        key_map = {
            Qt.Key.Key_Return: b"\r", 
            Qt.Key.Key_Backspace: b"\x7f", 
            Qt.Key.Key_Delete: b"\x1b[3~",
            Qt.Key.Key_Tab: b"\t",
            Qt.Key.Key_Up: b"\x1b[A", 
            Qt.Key.Key_Down: b"\x1b[B", 
            Qt.Key.Key_Right: b"\x1b[C",
            Qt.Key.Key_Left: b"\x1b[D", 
            Qt.Key.Key_Home: b"\x1b[H",
            Qt.Key.Key_End: b"\x1b[F",
            Qt.Key.Key_PageUp: b"\x1b[5~",
            Qt.Key.Key_PageDown: b"\x1b[6~",
            Qt.Key.Key_Escape: b"\x1b", 
            Qt.Key.Key_Space: b" "
        }
        
        if key in key_map: 
            os.write(self.master_fd, key_map[key])
        elif event.text(): 
            os.write(self.master_fd, event.text().encode('utf-8'))

    def cleanup(self):
        try:
            notifier = getattr(self, 'notifier', None)
            if notifier is not None:
                notifier.setEnabled(False)
                notifier.deleteLater()
                self.notifier = None
            if getattr(self, 'master_fd', None) is not None:
                os.close(self.master_fd)
                self.master_fd = None
            if getattr(self, 'pid', None):
                os.kill(self.pid, signal.SIGKILL)
                os.waitpid(self.pid, os.WNOHANG)
                self.pid = None
        except Exception:
            pass

class Plugin:
    def __init__(self, ktools):
        self.ktools = ktools
        self.name = "kshelladdon_terminal"
        self.widget = None
        self._unloaded = False
        QTimer.singleShot(200, self.register)

    def get_actions(self):
        return []
        
    def update_theme(self):
        if self.widget and hasattr(self.widget, "update_display"):
            self.widget.update_display()

    def unload(self):
        self._unloaded = True
        if self.widget:
            try:
                self.widget.cleanup()
            except Exception: 
                pass
                
            kshell_plugin = self.ktools.plugins.get("kshell")
            if kshell_plugin and hasattr(kshell_plugin, "shell") and kshell_plugin.shell:
                kshell_plugin.shell.unregister_tab("terminal")
                
            try:
                self.widget.deleteLater()
            except Exception:
                pass
            self.widget = None

    def register(self):
        if getattr(self, "_unloaded", False):
            return
        kshell_plugin = self.ktools.plugins.get("kshell")
        if kshell_plugin and hasattr(kshell_plugin, "shell") and kshell_plugin.shell:
            if not self.widget:
                self.widget = TerminalTab(kshell_plugin.shell)
                kshell_plugin.shell.register_tab("terminal", "terminal", self.widget)
        else:
            QTimer.singleShot(200, self.register)
