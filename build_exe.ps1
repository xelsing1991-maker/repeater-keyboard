$ErrorActionPreference = "Stop"

python -m pip install pyinstaller pynput PySide6-Essentials # установить отсутствующие зависимости для сборки
python -m PyInstaller --noconfirm --clean --onefile --windowed --name MacroRecorder macro_recorder_gui.py # собрать GUI в один EXE

Write-Host "Готово: dist\MacroRecorder.exe"
