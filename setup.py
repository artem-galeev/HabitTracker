"""
setup.py - Упрощенная сборка в EXE
"""

import os
import sys
import subprocess
import shutil
from pathlib import Path

def clean_build():
    """Очистка предыдущих сборок"""
    for folder in ['build', 'dist', '__pycache__']:
        if os.path.exists(folder):
            shutil.rmtree(folder)
            print(f"🧹 Удалено: {folder}")

    for pattern in ['*.spec']:
        for file in Path('.').glob(pattern):
            file.unlink()
            print(f"🧹 Удалено: {file}")

def find_main_file():
    """Поиск основного Python файла"""
    possible_names = [
        'program.py'
    ]

    # Сначала ищем по возможным именам
    for name in possible_names:
        if os.path.exists(name):
            return name

    # Ищем любой Python файл в текущей директории
    py_files = [f for f in os.listdir('.') if f.endswith('.py')]
    if py_files:
        return py_files[0]

    return None

def build_simple():
    """Простая сборка без сложных опций"""
    print("🔨 Сборка трекера привычек...")

    # Очищаем
    clean_build()

    # Находим основной файл
    main_file = find_main_file()
    if not main_file:
        print("❌ Не найден Python файл для сборки!")
        print("Поместите setup.py в ту же папку, где находится ваша программа.")
        return False

    print(f"📁 Основной файл: {main_file}")

    # Базовая команда PyInstaller (минимальные опции)
    base_cmd = [
        'pyinstaller',
        '--onefile',
        '--windowed',
        f'--name=HabitTracker',
        '--clean'
    ]

    # Проверяем существование файлов данных
    data_files = []
    if any(os.path.exists(f) for f in ['*.json', '*.csv']):
        # Добавляем только если файлы существуют
        for pattern in ['*.json', '*.csv']:
            if any(Path('.').glob(pattern)):
                data_files.append(f'--add-data={pattern};.')

    # Добавляем файлы данных если есть
    if data_files:
        cmd = base_cmd + data_files + [main_file]
    else:
        cmd = base_cmd + [main_file]

    print(f"\n🚀 Команда: {' '.join(cmd)}")

    try:
        print("\n⏳ Идет сборка... (это может занять несколько минут)")
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)

        # Проверяем результат
        exe_path = 'dist/HabitTracker.exe'
        if os.path.exists(exe_path):
            size = os.path.getsize(exe_path) / (1024*1024)
            print(f"\n✅ Сборка успешна!")
            print(f"📁 Файл: {exe_path}")
            print(f"📦 Размер: {size:.1f} MB")

            # Копируем файлы данных рядом с EXE
            print("\n📄 Копирование файлов данных...")
            for pattern in ['*.json', '*.csv']:
                for file in Path('.').glob(pattern):
                    shutil.copy2(file, 'dist/')
                    print(f"  ✓ {file.name}")

            return True
        else:
            print("❌ EXE файл не создан!")
            return False

    except subprocess.CalledProcessError as e:
        print(f"\n❌ Ошибка PyInstaller!")
        print(f"Код ошибки: {e.returncode}")
        if e.stderr:
            print(f"Ошибка:\n{e.stderr[:500]}...")  # Показываем первые 500 символов
        return False
    except Exception as e:
        print(f"\n❌ Неожиданная ошибка: {e}")
        return False

def build_debug():
    """Сборка с отладкой (с консолью)"""
    print("🔧 Сборка с отладкой...")

    main_file = find_main_file()
    if not main_file:
        return False

    clean_build()

    cmd = [
        'pyinstaller',
        '--onefile',
        f'--name=HabitTracker_Debug',
        '--clean',
        main_file
    ]

    print(f"🚀 Команда: {' '.join(cmd)}")

    try:
        subprocess.run(cmd, check=True)
        print("\n✅ Отладочная сборка готова!")
        print("📁 Файл: dist/HabitTracker_Debug.exe")
        print("ℹ️  Запускайте через командную строку для просмотра ошибок.")
        return True
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        return False

def main():
    print("=" * 50)
    print("🔨 Сборка Трекера Привычек в EXE")
    print("=" * 50)

    print("\n📋 Выберите тип сборки:")
    print("  1. Простая сборка (рекомендуется)")
    print("  2. Сборка с отладкой (показывает консоль)")
    print("  3. Выход")

    try:
        choice = input("\nВаш выбор (1-3): ").strip()

        if choice == '1':
            success = build_simple()
        elif choice == '2':
            success = build_debug()
        elif choice == '3':
            print("👋 Выход")
            return
        else:
            print("❌ Неверный выбор!")
            return

        if success:
            print("\n" + "=" * 50)
            print("🎉 Готово! Программу можно запускать.")
            print("=" * 50)
            print("\n📋 Инструкция:")
            print("1. Файл HabitTracker.exe находится в папке 'dist'")
            print("2. Скопируйте его в удобное место")
            print("3. Запускайте двойным кликом")
            print("\n⚠️  Если программа не запускается:")
            print("   - Установите Visual C++ Redistributable")
            print("   - Или попробуйте сборку с отладкой")
        else:
            print("\n❌ Сборка не удалась!")
            print("Попробуйте:")
            print("1. Установить PyInstaller: pip install pyinstaller")
            print("2. Проверить, нет ли ошибок в коде Python")

    except KeyboardInterrupt:
        print("\n\n👋 Прервано пользователем")
    except Exception as e:
        print(f"\n❌ Ошибка: {e}")

if __name__ == "__main__":
    # Проверяем PyInstaller
    try:
        import PyInstaller
    except ImportError:
        print("❌ PyInstaller не установлен!")
        print("Установите: pip install pyinstaller")
        sys.exit(1)

    main()
    input("\nНажмите Enter для выхода...")