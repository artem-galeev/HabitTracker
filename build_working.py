import os
import subprocess
import sys


def check_python_version():
    """Проверяем версию Python"""
    version = sys.version_info
    print(f"🐍 Python {version.major}.{version.minor}.{version.micro}")

    if version.major == 3 and version.minor >= 13:
        print("⚠️  Внимание: Python 3.13 может быть нестабилен с PyInstaller")
        print("Рекомендуется использовать Python 3.11 или 3.12")
        return False
    return True


def simple_build():
    """Максимально простая сборка"""
    print("\n🔨 Начинаю сборку...")

    # Ищем основной файл
    main_file = None
    for f in os.listdir('.'):
        if f.endswith('.py') and 'demo' in f.lower():
            main_file = f
            break

    if not main_file:
        for f in os.listdir('.'):
            if f.endswith('.py'):
                main_file = f
                break

    if not main_file:
        print("❌ Не найден Python файл!")
        return False

    print(f"📁 Основной файл: {main_file}")

    # Пробуем разные варианты команд
    commands = [
        # Вариант 1: Максимально просто
        ['pyinstaller', '--name=HabitTracker', main_file],

        # Вариант 2: С окном
        ['pyinstaller', '--windowed', '--name=HabitTracker', main_file],

        # Вариант 3: В папку (не onefile)
        ['pyinstaller', '--onedir', '--windowed', '--name=HabitTracker', main_file],
    ]

    for i, cmd in enumerate(commands, 1):
        print(f"\n🔧 Попытка {i}: {' '.join(cmd)}")

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

            if result.returncode == 0:
                print("✅ Успешно!")

                # Проверяем результат
                if '--onedir' in cmd:
                    exe_path = 'dist/HabitTracker/HabitTracker.exe'
                else:
                    exe_path = 'dist/HabitTracker.exe'

                if os.path.exists(exe_path):
                    print(f"🎉 EXE создан: {exe_path}")
                    print(f"📦 Размер: {os.path.getsize(exe_path) / (1024 * 1024):.1f} MB")

                    # Копируем файлы данных
                    print("\n📄 Копирую файлы данных...")
                    for pattern in ['*.json', '*.csv', '*.txt']:
                        for file in os.listdir('.'):
                            if file.endswith(pattern.replace('*.', '')):
                                target_dir = 'dist' if '--onedir' not in cmd else 'dist/HabitTracker'
                                os.system(f'copy "{file}" "{target_dir}"')
                                print(f"  ✓ {file}")

                    return True
            else:
                print(f"❌ Ошибка: {result.stderr[:200]}...")

        except subprocess.TimeoutExpired:
            print("⏰ Таймаут! Слишком долго...")
        except Exception as e:
            print(f"❌ Исключение: {e}")

    return False


def main():
    print("=" * 50)
    print("🔨 АВТОМАТИЧЕСКАЯ СБОРКА EXE")
    print("=" * 50)

    check_python_version()

    print("\n📋 Проверка PyInstaller...")
    try:
        import PyInstaller
        print("✅ PyInstaller установлен")
    except ImportError:
        print("❌ PyInstaller не установлен")
        print("Устанавливаю...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])

    print("\n" + "=" * 50)

    if simple_build():
        print("\n" + "=" * 50)
        print("🎉 СБОРКА ЗАВЕРШЕНА УСПЕШНО!")
        print("=" * 50)
        print("\n📋 ИНСТРУКЦИЯ:")
        print("1. Перейди в папку 'dist'")
        print("2. Запусти HabitTracker.exe")
        print("3. Если не запускается - попробуй версию в папке")
    else:
        print("\n" + "=" * 50)
        print("😞 СБОРКА НЕ УДАЛАСЬ")
        print("=" * 50)
        print("\n💡 РЕШЕНИЯ:")
        print("1. Установи Python 3.11 или 3.12")
        print("2. Проверь код на ошибки")
        print("3. Попробуй собрать вручную:")
        print("   pyinstaller --onedir --windowed program.py")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n👋 Прервано")
    except Exception as e:
        print(f"\n❌ Критическая ошибка: {e}")

    input("\nНажми Enter для выхода...")