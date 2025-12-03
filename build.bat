@echo off
echo Сборка Трекера Привычек в EXE...
echo.

REM Проверяем Python
python --version >nul 2>&1
if errorlevel 1 (
    echo Ошибка: Python не найден!
    echo Установите Python с https://python.org
    pause
    exit /b 1
)

REM Запускаем сборку
python setup.py

pause