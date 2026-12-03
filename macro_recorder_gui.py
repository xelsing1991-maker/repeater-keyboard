import ctypes
import os
import pickle
import sys
import threading
import time

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (QApplication, QFileDialog, QGridLayout, QGroupBox,
    QLabel, QMainWindow, QMessageBox, QPushButton, QSpinBox, QTextEdit,
    QVBoxLayout, QWidget)
from pynput import keyboard, mouse

NUMPAD1, NUMPAD2, NUMPAD3 = 97, 98, 99
NUMPAD4, NUMPAD5, NUMPAD6 = 100, 101, 102
CONTROL_KEYS = {NUMPAD1, NUMPAD2, NUMPAD3, NUMPAD4, NUMPAD5, NUMPAD6}
EVENT_TYPES = {"key_press", "key_release", "mouse_move", "mouse_press",
               "mouse_release", "mouse_scroll"}


class Signals(QObject):
    log = Signal(str)
    status = Signal(str)
    refresh = Signal()
    record = Signal()
    stop_record = Signal()
    play = Signal()
    pause = Signal()
    save = Signal()
    load = Signal()
    close = Signal()


class MacroRecorder(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Запись и воспроизведение макросов")
        self.resize(720, 580)
        self.setMinimumSize(640, 520)
        self.keyboard_controller = keyboard.Controller()
        self.mouse_controller = mouse.Controller()
        self.lock = threading.RLock()
        self.recording = self.playing = self.closing = False
        self.events = []
        self.record_start_time = 0.0
        self.stop_event = threading.Event()
        self.pause_event = threading.Event()
        self.signals = Signals()
        self._build_ui()
        self._connect_signals()
        self._start_listeners()
        default = os.path.join(self.app_directory(), "macro.pkl")
        if os.path.isfile(default):
            self.load_macro(default, show_dialog=False)

    @staticmethod
    def app_directory():
        return os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))

    def _build_ui(self):
        body = QWidget()
        self.setCentralWidget(body)
        layout = QVBoxLayout(body)
        title = QLabel("Запись макросов клавиатуры и мыши")
        title.setStyleSheet("font-size: 20px; font-weight: 600")
        layout.addWidget(title)
        layout.addWidget(QLabel("Управление кнопками окна или клавишами NumPad 1–6."))

        state = QGroupBox("Состояние")
        state_layout = QVBoxLayout(state)
        self.status_label = QLabel("Готово к работе")
        self.path_label = QLabel("Макрос не выбран")
        self.path_label.setWordWrap(True)
        self.path_label.setStyleSheet("color: #666")
        state_layout.addWidget(self.status_label)
        state_layout.addWidget(self.path_label)
        layout.addWidget(state)

        controls = QGroupBox("Управление")
        grid = QGridLayout(controls)
        self.record_button = QPushButton("● Начать запись")
        self.stop_record_button = QPushButton("■ Остановить запись")
        self.play_button = QPushButton("▶ Воспроизвести")
        self.stop_play_button = QPushButton("■ Остановить воспроизведение")
        self.save_button = QPushButton("Сохранить макрос...")
        self.load_button = QPushButton("Загрузить макрос...")
        self.repeat_spin = QSpinBox()
        self.repeat_spin.setRange(1, 1_000_000)
        self.repeat_spin.setValue(1)
        grid.addWidget(self.record_button, 0, 0)
        grid.addWidget(self.stop_record_button, 0, 1)
        grid.addWidget(QLabel("Количество повторов:"), 1, 0)
        grid.addWidget(self.repeat_spin, 1, 1)
        grid.addWidget(self.play_button, 2, 0)
        grid.addWidget(self.stop_play_button, 2, 1)
        grid.addWidget(self.save_button, 3, 0)
        grid.addWidget(self.load_button, 3, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        layout.addWidget(controls)

        log_box = QGroupBox("Журнал")
        log_layout = QVBoxLayout(log_box)
        self.log_widget = QTextEdit()
        self.log_widget.setReadOnly(True)
        log_layout.addWidget(self.log_widget)
        layout.addWidget(log_box, 1)
        hotkeys = QLabel("NumPad 1 — запись | NumPad 2 — стоп | NumPad 3 — запуск\n"
                         "NumPad 4 — пауза/продолжить | NumPad 5 — сохранить | NumPad 6 — загрузить")
        hotkeys.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(hotkeys)
        self._refresh()

    def _connect_signals(self):
        self.record_button.clicked.connect(self.start_recording)
        self.stop_record_button.clicked.connect(self.stop_recording)
        self.play_button.clicked.connect(self.start_playback)
        self.stop_play_button.clicked.connect(self.stop_playback)
        self.save_button.clicked.connect(self.save_macro)
        self.load_button.clicked.connect(self.load_macro)
        self.signals.log.connect(self._append_log)
        self.signals.status.connect(self.status_label.setText)
        self.signals.refresh.connect(self._refresh)
        self.signals.record.connect(self.start_recording)
        self.signals.stop_record.connect(self.stop_recording)
        self.signals.play.connect(self.start_playback)
        self.signals.pause.connect(self.toggle_pause)
        self.signals.save.connect(self.save_macro)
        self.signals.load.connect(self.load_macro)
        self.signals.close.connect(self.close)

    def _start_listeners(self):
        self.mouse_listener = mouse.Listener(on_move=self.on_mouse_move,
            on_click=self.on_mouse_click, on_scroll=self.on_mouse_scroll)
        self.keyboard_listener = keyboard.Listener(on_press=self.on_key_press,
            on_release=self.on_key_release)
        self.mouse_listener.start()
        self.keyboard_listener.start()
        self.log("Обработчики клавиатуры и мыши запущены.")

    def log(self, text):
        self.signals.log.emit(text)

    def _append_log(self, text):
        self.log_widget.append(f"[{time.strftime('%H:%M:%S')}] {text}")

    def set_status(self, text):
        self.signals.status.emit(text)
        self.signals.refresh.emit()

    def _refresh(self):
        idle = not self.recording and not self.playing
        self.record_button.setEnabled(idle)
        self.stop_record_button.setEnabled(self.recording)
        self.play_button.setEnabled(idle)
        self.stop_play_button.setEnabled(self.playing)
        self.save_button.setEnabled(idle)
        self.load_button.setEnabled(idle)
        self.repeat_spin.setEnabled(idle)

    def start_recording(self):
        with self.lock:
            if self.playing or self.recording:
                return
            self.events = []
            self.record_start_time = time.perf_counter()
            self.recording = True
        self.set_status("Идёт запись макроса")
        self.log("Запись началась; предыдущий макрос в памяти очищен.")

    def stop_recording(self):
        with self.lock:
            if not self.recording:
                return
            self.recording = False
            count = len(self.events)
        self.set_status(f"Запись остановлена — событий: {count}")
        self.log(f"Запись остановлена. Событий: {count}.")

    def add_event(self, event):
        if self.recording and not self.playing:
            with self.lock:
                if self.recording:
                    self.events.append((time.perf_counter() - self.record_start_time, event))

    def save_macro(self):
        with self.lock:
            if self.recording or self.playing:
                return
            if not self.events:
                QMessageBox.warning(self, "Сохранение", "Нет записанного или загруженного макроса.")
                return
            data = list(self.events)
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить макрос",
            os.path.join(self.app_directory(), "macro.pkl"),
            "Файлы макросов (*.pkl);;Все файлы (*.*)")
        if not path:
            return
        if not os.path.splitext(path)[1]:
            path += ".pkl"
        try:
            with open(path, "wb") as file:
                pickle.dump(data, file, protocol=pickle.HIGHEST_PROTOCOL)
            self.path_label.setText(f"Файл: {path}")
            self.set_status(f"Макрос сохранён — событий: {len(data)}")
            self.log(f"Макрос сохранён: {path}")
        except OSError as error:
            QMessageBox.critical(self, "Ошибка сохранения", str(error))

    def load_macro(self, path=None, show_dialog=True):
        if isinstance(path, bool):
            path = None
        if self.recording or self.playing:
            return
        if path is None:
            path, _ = QFileDialog.getOpenFileName(self, "Загрузить макрос",
                self.app_directory(), "Файлы макросов (*.pkl);;Все файлы (*.*)")
        if not path:
            return
        try:
            with open(path, "rb") as file:
                data = pickle.load(file)
            self.validate_macro(data)
            with self.lock:
                self.events = data
            self.path_label.setText(f"Файл: {path}")
            self.set_status(f"Макрос загружен — событий: {len(data)}")
            self.log(f"Макрос загружен: {path}. Событий: {len(data)}.")
        except (OSError, pickle.PickleError, EOFError, ValueError, TypeError) as error:
            if show_dialog:
                QMessageBox.critical(self, "Ошибка загрузки", str(error))
            self.log(f"Ошибка загрузки {path}: {error}")

    @staticmethod
    def validate_macro(data):
        if not isinstance(data, list):
            raise ValueError("Некорректный формат файла макроса.")
        for item in data:
            if not isinstance(item, tuple) or len(item) != 2:
                raise ValueError("Некорректная запись события.")
            event_time, event = item
            if not isinstance(event_time, (int, float)) or event_time < 0:
                raise ValueError("Некорректное время события.")
            if not isinstance(event, tuple) or not event or event[0] not in EVENT_TYPES:
                raise ValueError("Неизвестный тип события.")

    def start_playback(self):
        repeats = self.repeat_spin.value()
        with self.lock:
            if self.recording or self.playing:
                return
            if not self.events:
                QMessageBox.warning(self, "Воспроизведение", "Сначала запишите или загрузите макрос.")
                return
            self.playing = True
            events = list(self.events)
            data = [(event_time, event) for index, (event_time, event) in enumerate(events)
                    if event[0] != "mouse_move" or
                    (index + 1 < len(events) and
                     events[index + 1][1][0] in {"mouse_press", "mouse_release"})]
            self.stop_event.clear()
            self.pause_event.clear()
        self.set_status(f"Воспроизведение — повторов: {repeats}")
        threading.Thread(target=self._play, args=(data, repeats), daemon=True).start()

    def _play(self, data, repeats):
        try:
            for index in range(repeats):
                if self.stop_event.is_set() or self.closing:
                    break
                self.log(f"Повтор {index + 1} из {repeats}.")
                previous = 0.0
                for event_time, event in data:
                    delay = max(0.0, event_time - previous)
                    if self._wait_playback(delay):
                        break
                    previous = event_time
                    self._execute(event)
                if index < repeats - 1 and self._wait_playback(0.2):
                    break
        finally:
            with self.lock:
                self.playing = False
            self.pause_event.clear()
            stopped = self.stop_event.is_set()
            self.set_status("Воспроизведение остановлено" if stopped else "Воспроизведение завершено")
            self.log("Воспроизведение остановлено." if stopped else "Воспроизведение завершено.")

    def _execute(self, event):
        try:
            kind = event[0]
            if kind == "key_press": self.keyboard_controller.press(event[1])
            elif kind == "key_release": self.keyboard_controller.release(event[1])
            elif kind == "mouse_move":
                if not ctypes.windll.user32.SetCursorPos(int(event[1]), int(event[2])):
                    raise ctypes.WinError()
            elif kind == "mouse_press": self.mouse_controller.press(event[1])
            elif kind == "mouse_release": self.mouse_controller.release(event[1])
            elif kind == "mouse_scroll": self.mouse_controller.scroll(event[1], event[2])
        except Exception as error:
            self.log(f"Ошибка события {event[0]}: {error}")

    def stop_playback(self):
        if self.playing:
            self.stop_event.set()

    def toggle_pause(self):
        if not self.playing:
            return
        if self.pause_event.is_set():
            self.pause_event.clear()
            self.set_status("Воспроизведение продолжено")
            self.log("Воспроизведение продолжено.")
        else:
            self.pause_event.set()
            self.set_status("Воспроизведение на паузе")
            self.log("Воспроизведение поставлено на паузу.")

    def _wait_playback(self, delay):
        remaining = delay
        while remaining > 0:
            if self.stop_event.is_set() or self.closing:
                return True
            if self.pause_event.is_set():
                if self.stop_event.wait(0.05):
                    return True
                continue
            started = time.perf_counter()
            if self.stop_event.wait(min(0.05, remaining)):
                return True
            remaining -= time.perf_counter() - started
        return self.stop_event.is_set() or self.closing

    def on_key_press(self, key):
        if self.closing:
            return False
        vk = getattr(key, "vk", None)
        signal = {NUMPAD1: self.signals.record, NUMPAD2: self.signals.stop_record,
                  NUMPAD3: self.signals.play, NUMPAD4: self.signals.pause,
                  NUMPAD5: self.signals.save, NUMPAD6: self.signals.load}.get(vk)
        if signal:
            signal.emit()
            return None
        if self.recording and not self.playing:
            self.add_event(("key_press", key))

    def on_key_release(self, key):
        if getattr(key, "vk", None) not in CONTROL_KEYS and self.recording and not self.playing:
            self.add_event(("key_release", key))

    def on_mouse_move(self, x, y):
        pass

    def on_mouse_click(self, x, y, button, pressed):
        if self.recording and not self.playing:
            self.add_event(("mouse_move", x, y))
            self.add_event(("mouse_press" if pressed else "mouse_release", button))

    def on_mouse_scroll(self, _x, _y, dx, dy):
        if self.recording and not self.playing: self.add_event(("mouse_scroll", dx, dy))

    def closeEvent(self, event):
        self.closing = True
        self.recording = False
        self.stop_event.set()
        self.keyboard_listener.stop()
        self.mouse_listener.stop()
        event.accept()


def main():
    app = QApplication(sys.argv)
    window = MacroRecorder()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
