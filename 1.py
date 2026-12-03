import time
import threading
import pickle
import os

from pynput import keyboard, mouse


# =========================
# НАСТРОЙКИ
# =========================

NUMPAD1 = 97
NUMPAD2 = 98
NUMPAD3 = 99
NUMPAD4 = 100
NUMPAD5 = 101
NUMPAD6 = 102

MACRO_FILE = "macro.pkl"


# =========================
# КОНТРОЛЛЕРЫ
# =========================

keyboard_controller = keyboard.Controller()
mouse_controller = mouse.Controller()


# =========================
# СОСТОЯНИЕ
# =========================

recording = False
playing = False
running = True

events = []

record_start_time = 0

lock = threading.Lock()

keyboard_listener = None
mouse_listener = None


# =========================
# СОХРАНЕНИЕ МАКРОСА
# =========================

def save_macro():
    global events

    if not events:
        print("⚠ Нет записанного макроса для сохранения.")
        return

    try:
        with open(MACRO_FILE, "wb") as f:
            pickle.dump(events, f)

        print(f"💾 Макрос сохранён: {MACRO_FILE}")
        print(f"📦 Событий: {len(events)}")

    except Exception as e:
        print(f"❌ Ошибка сохранения: {e}")


# =========================
# ЗАГРУЗКА МАКРОСА
# =========================

def load_macro():
    global events

    if not os.path.exists(MACRO_FILE):
        print(f"⚠ Файл {MACRO_FILE} не найден.")
        return

    try:
        with open(MACRO_FILE, "rb") as f:
            loaded_events = pickle.load(f)

        with lock:
            events = loaded_events

        print(f"📂 Макрос загружен: {MACRO_FILE}")
        print(f"📦 Событий: {len(events)}")

    except Exception as e:
        print(f"❌ Ошибка загрузки: {e}")


# =========================
# НАЧАТЬ ЗАПИСЬ
# =========================

def start_recording():
    global recording
    global events
    global record_start_time

    with lock:

        if playing:
            print("⚠ Сейчас выполняется воспроизведение.")
            return

        if recording:
            print("⚠ Запись уже идёт.")
            return

        events = []

        record_start_time = time.perf_counter()

        recording = True

    print("")
    print("🔴 ЗАПИСЬ НАЧАЛАСЬ")
    print("NumPad 2 — остановить")
    print("")


# =========================
# ОСТАНОВИТЬ ЗАПИСЬ
# =========================

def stop_recording():
    global recording

    with lock:

        if not recording:
            return

        recording = False

        count = len(events)

    print("")
    print("⏹ ЗАПИСЬ ОСТАНОВЛЕНА")
    print(f"📦 Записано событий: {count}")
    print("💾 NumPad 5 — сохранить")
    print("▶ NumPad 3 — воспроизвести")
    print("")


# =========================
# ДОБАВЛЕНИЕ СОБЫТИЯ
# =========================

def add_event(event):

    if not recording or playing:
        return

    event_time = time.perf_counter() - record_start_time

    with lock:
        events.append(
            (
                event_time,
                event
            )
        )


# =========================
# ВЫПОЛНЕНИЕ ОДНОГО ПРОХОДА
# =========================

def play_once(events_copy):

    previous_time = 0

    for event_time, event in events_copy:

        if not running:
            break

        delay = event_time - previous_time

        if delay > 0:
            time.sleep(delay)

        previous_time = event_time

        event_type = event[0]

        try:

            # -------------------------
            # КЛАВИАТУРА
            # -------------------------

            if event_type == "key_press":

                key = event[1]

                keyboard_controller.press(key)


            elif event_type == "key_release":

                key = event[1]

                keyboard_controller.release(key)


            # -------------------------
            # МЫШЬ
            # -------------------------

            elif event_type == "mouse_move":

                x = event[1]
                y = event[2]

                mouse_controller.position = (x, y)


            elif event_type == "mouse_press":

                button = event[1]

                mouse_controller.press(button)


            elif event_type == "mouse_release":

                button = event[1]

                mouse_controller.release(button)


            elif event_type == "mouse_scroll":

                dx = event[1]
                dy = event[2]

                mouse_controller.scroll(dx, dy)


        except Exception as e:

            print(
                f"⚠ Ошибка воспроизведения "
                f"{event_type}: {e}"
            )


# =========================
# ВОСПРОИЗВЕДЕНИЕ
# =========================

def play_recording(repeat_count):
    global playing

    with lock:

        if recording:
            print("⚠ Сначала остановите запись.")
            return

        if playing:
            print("⚠ Макрос уже выполняется.")
            return

        if not events:
            print("⚠ Нет записанных действий.")
            return

        playing = True

        events_copy = list(events)

    print("")
    print("==============================")
    print("▶ ВОСПРОИЗВЕДЕНИЕ")
    print(f"🔁 Повторов: {repeat_count}")
    print("==============================")
    print("")

    try:

        for i in range(repeat_count):

            if not running:
                break

            print(
                f"▶ Повтор {i + 1}/{repeat_count}"
            )

            play_once(events_copy)

            # небольшая пауза между повторами
            if i < repeat_count - 1:
                time.sleep(0.2)

    finally:

        with lock:
            playing = False

        print("")
        print("✅ ВОСПРОИЗВЕДЕНИЕ ЗАВЕРШЕНО")
        print("")


# =========================
# СПРОСИТЬ КОЛИЧЕСТВО ПОВТОРОВ
# =========================

def ask_repeat_count():

    try:

        print("")
        value = input(
            "🔁 Сколько раз повторить макрос? "
        )

        repeat_count = int(value)

        if repeat_count <= 0:
            print("⚠ Количество должно быть больше 0.")
            return

        play_recording(repeat_count)

    except ValueError:

        print("⚠ Нужно ввести целое число.")

    except Exception as e:

        print(f"❌ Ошибка: {e}")


# =========================
# КЛАВИАТУРА
# =========================

def on_key_press(key):
    global running

    vk = getattr(key, "vk", None)


    # -------------------------
    # NUMPAD 1
    # НАЧАТЬ ЗАПИСЬ
    # -------------------------

    if vk == NUMPAD1:

        if not recording:
            start_recording()

        return


    # -------------------------
    # NUMPAD 2
    # ОСТАНОВИТЬ ЗАПИСЬ
    # -------------------------

    if vk == NUMPAD2:

        if recording:
            stop_recording()

        return


    # -------------------------
    # NUMPAD 3
    # ВОСПРОИЗВЕСТИ
    # -------------------------

    if vk == NUMPAD3:

        if not playing:

            thread = threading.Thread(
                target=ask_repeat_count,
                daemon=True
            )

            thread.start()

        return


    # -------------------------
    # NUMPAD 4
    # ВЫХОД
    # -------------------------

    if vk == NUMPAD4:

        print("")
        print("👋 Выход из программы")

        running = False

        if mouse_listener:
            mouse_listener.stop()

        return False


    # -------------------------
    # NUMPAD 5
    # СОХРАНИТЬ
    # -------------------------

    if vk == NUMPAD5:

        save_macro()

        return


    # -------------------------
    # NUMPAD 6
    # ЗАГРУЗИТЬ
    # -------------------------

    if vk == NUMPAD6:

        load_macro()

        return


    # -------------------------
    # ЗАПИСЬ ОБЫЧНЫХ КЛАВИШ
    # -------------------------

    if recording and not playing:

        add_event(
            (
                "key_press",
                key
            )
        )


def on_key_release(key):

    vk = getattr(key, "vk", None)

    # NumPad 1-6 не записываются
    if vk in (
        NUMPAD1,
        NUMPAD2,
        NUMPAD3,
        NUMPAD4,
        NUMPAD5,
        NUMPAD6
    ):
        return

    if recording and not playing:

        add_event(
            (
                "key_release",
                key
            )
        )


# =========================
# ДВИЖЕНИЕ МЫШИ
# =========================

def on_mouse_move(x, y):

    if recording and not playing:

        add_event(
            (
                "mouse_move",
                x,
                y
            )
        )


# =========================
# КЛИКИ МЫШИ
# =========================

def on_mouse_click(x, y, button, pressed):

    if not recording or playing:
        return

    # Записываем точную позицию клика
    add_event(
        (
            "mouse_move",
            x,
            y
        )
    )

    if pressed:

        add_event(
            (
                "mouse_press",
                button
            )
        )

    else:

        add_event(
            (
                "mouse_release",
                button
            )
        )


# =========================
# КОЛЕСО МЫШИ
# =========================

def on_mouse_scroll(x, y, dx, dy):

    if recording and not playing:

        add_event(
            (
                "mouse_scroll",
                dx,
                dy
            )
        )


# =========================
# ЗАПУСК
# =========================

print("""
==========================================

⌨🖱 MACRO RECORDER

NumPad 1 — 🔴 начать запись
NumPad 2 — ⏹ остановить запись
NumPad 3 — ▶ воспроизвести
NumPad 4 — ❌ выйти

NumPad 5 — 💾 сохранить макрос
NumPad 6 — 📂 загрузить макрос

Записывается:

⌨ клавиатура
🖱 движение мыши
🖱 клики
🖱 колесо
⏱ задержки

==========================================
""")


# Автоматически загружаем старый макрос,
# если файл существует
if os.path.exists(MACRO_FILE):

    print("📂 Найден сохранённый макрос.")

    load_macro()


mouse_listener = mouse.Listener(
    on_move=on_mouse_move,
    on_click=on_mouse_click,
    on_scroll=on_mouse_scroll
)


keyboard_listener = keyboard.Listener(
    on_press=on_key_press,
    on_release=on_key_release
)


mouse_listener.start()
keyboard_listener.start()


keyboard_listener.join()

mouse_listener.stop()
mouse_listener.join()
