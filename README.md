# Repeater Keyboard — запись макросов клавиатуры и мыши для Windows

Repeater Keyboard (MacroRecorder) записывает нажатия клавиш, движения мыши, клики и прокрутку. Программа воспроизводит действия с исходными интервалами и заданным числом повторов. Макросы можно сохранять в файл и запускать повторно.

## Запуск из исходников

Понадобятся Windows и Python 3.9 или новее. В PowerShell из папки проекта выполните:

```powershell
python -m pip install -r requirements.txt
python macro_recorder_gui.py
```

## Как записать и повторить действия

1. Нажмите **Начать запись** и выполните нужные действия.
2. Нажмите **Остановить запись**. При необходимости сохраните макрос в файл .pkl.
3. Укажите количество повторов и нажмите **Воспроизвести**. Чтобы прервать цикл, нажмите **Остановить воспроизведение**.

Для повторного использования нажмите **Загрузить макрос**. Открывайте только свои файлы .pkl или файлы из доверенного источника. Во время записи избегайте ввода паролей и других секретов.

### Горячие клавиши

| Клавиша | Действие |
| --- | --- |
| NumPad 1 | Начать запись |
| NumPad 2 | Остановить запись |
| NumPad 3 | Запустить воспроизведение |
| NumPad 4 | Пауза или продолжение |
| NumPad 5 | Сохранить макрос |
| NumPad 6 | Загрузить макрос |

## Сборка EXE

В папке проекта запустите в PowerShell:

```powershell
.\build_exe.ps1
```

Скрипт устанавливает зависимости сборки и создаёт файл dist\MacroRecorder.exe с помощью PyInstaller. Графический интерфейс использует PySide6, обработка клавиатуры и мыши работает через pynput. Файл 1.py содержит консольный вариант.

## Windows keyboard and mouse macro recorder

Record keystrokes, mouse movement, clicks, and scrolling. Replay actions with their original timing, set the repeat count, and save or load macros. The Windows desktop interface is built with Python, PySide6, and pynput.
