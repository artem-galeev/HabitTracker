import sys
import json
import os
import re
import csv
import pickle
from datetime import datetime, timedelta
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                             QLabel, QLineEdit, QPushButton, QListWidget, QListWidgetItem,
                             QTextEdit, QRadioButton, QButtonGroup, QMessageBox, QFrame,
                             QProgressBar, QDialog, QFormLayout, QSpinBox, QDialogButtonBox,
                             QTableWidget, QTableWidgetItem, QHeaderView, QTabWidget,
                             QFileDialog, QInputDialog, QAction, QToolBar, QGraphicsOpacityEffect,
                             QComboBox)
from PyQt5.QtCore import Qt, pyqtSignal, QPropertyAnimation
from PyQt5.QtGui import QFont, QIcon, QColor

import matplotlib
matplotlib.use('Qt5Agg')  # Используем Qt5 как бэкенд
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qt5agg import NavigationToolbar2QT as NavigationToolbar
from matplotlib.figure import Figure
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import random


# Классы исключений
class HabitTrackerException(Exception):
    """Базовое исключение для всего приложения"""
    pass


class InvalidHabitNameError(HabitTrackerException):
    """Некорректное название привычки"""

    def __init__(self, name, reason):
        self.name = name
        self.reason = reason
        super().__init__(f"Некорректное название привычки '{name}': {reason}")


class DuplicateHabitError(HabitTrackerException):
    """Дублирование привычки"""

    def __init__(self, name):
        self.name = name
        super().__init__(f"Привычка с названием '{name}' уже существует")


class InvalidGoalError(HabitTrackerException):
    """Некорректное значение цели"""

    def __init__(self, goal, min_days=1, max_days=3650):
        self.goal = goal
        self.min_days = min_days
        self.max_days = max_days
        super().__init__(f"Цель должна быть от {min_days} до {max_days} дней, получено: {goal}")


class NegativeProgressError(HabitTrackerException):
    """Отрицательный прогресс"""

    def __init__(self, progress):
        self.progress = progress
        super().__init__(f"Прогресс не может быть отрицательным: {progress}")


class GoalAlreadyAchievedError(HabitTrackerException):
    """Цель уже достигнута"""

    def __init__(self, habit_name, current_progress, goal):
        self.habit_name = habit_name
        self.current_progress = current_progress
        self.goal = goal
        super().__init__(f"Привычка '{habit_name}' уже достигла цели {current_progress}/{goal}")


class HabitNotFoundError(HabitTrackerException):
    """Привычка не найдена"""

    def __init__(self, habit_name=None):
        self.habit_name = habit_name
        super().__init__(f"Привычка '{habit_name}' не найдена")


class AddHabitDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setup_ui()

    def setup_ui(self):
        self.setWindowTitle("Добавить привычку")
        self.setFixedSize(500, 500)


        layout = QVBoxLayout()

        # Название привычки
        name_layout = QVBoxLayout()
        name_label = QLabel("Название привычки:")
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Введите название привычки (только буквы, минимум 2 символа)")
        name_layout.addWidget(name_label)
        name_layout.addWidget(self.name_input)

        # Тип привычки
        type_layout = QVBoxLayout()
        type_label = QLabel("Тип привычки:")
        self.good_radio = QRadioButton("Хорошая привычка")
        self.bad_radio = QRadioButton("Плохая привычка")
        self.good_radio.setChecked(True)

        type_layout.addWidget(type_label)
        type_layout.addWidget(self.good_radio)
        type_layout.addWidget(self.bad_radio)

        # Описание
        desc_layout = QVBoxLayout()
        desc_label = QLabel("Описание:")
        self.desc_input = QTextEdit()
        self.desc_input.setMaximumHeight(100)
        self.desc_input.setPlaceholderText("Описание привычки (необязательно)")

        desc_layout.addWidget(desc_label)
        desc_layout.addWidget(self.desc_input)

        # Цель
        goal_layout = QVBoxLayout()
        goal_label = QLabel("Цель (в днях):")
        self.goal_input = QSpinBox()
        self.goal_input.setRange(1, 3650)
        self.goal_input.setValue(21)
        self.goal_input.setSuffix(" дней")

        goal_layout.addWidget(goal_label)
        goal_layout.addWidget(self.goal_input)

        # Кнопки
        button_layout = QHBoxLayout()
        self.add_button = QPushButton("Добавить привычку")
        self.cancel_button = QPushButton("Отмена")

        self.add_button.setStyleSheet("background-color: #4CAF50; color: white; padding: 10px;")
        self.cancel_button.setStyleSheet("background-color: #f44336; color: white; padding: 10px;")

        button_layout.addWidget(self.add_button)
        button_layout.addWidget(self.cancel_button)

        # Добавляем все в основной layout
        layout.addLayout(name_layout)
        layout.addLayout(type_layout)
        layout.addLayout(desc_layout)
        layout.addLayout(goal_layout)
        layout.addLayout(button_layout)

        self.setLayout(layout)

        # Подключаем сигналы
        self.add_button.clicked.connect(self.validate_and_accept)
        self.cancel_button.clicked.connect(self.reject)

    def validate_habit_name(self, name):
        """Валидация названия привычки"""
        name = name.strip()

        # Проверка на пустое название
        if not name:
            raise InvalidHabitNameError(name, "Название не может быть пустым")

        # Проверка на одну букву
        if len(name) == 1:
            raise InvalidHabitNameError(name, "Название должно содержать минимум 2 символа")

        # Проверка на наличие цифр
        if re.search(r'\d', name):
            raise InvalidHabitNameError(name, "Название не должно содержать цифры")

        # Проверка на специальные символы (кроме пробелов и дефисов)
        if not re.match(r'^[a-zA-Zа-яА-ЯёЁ\s\-]+$', name):
            raise InvalidHabitNameError(name, "Название должно содержать только буквы, пробелы и дефисы")

        return name

    def validate_and_accept(self):
        """Валидация и принятие диалога"""
        try:
            habit_data = self.get_habit_data()
            self.accept()
        except HabitTrackerException as e:
            QMessageBox.warning(self, "Ошибка валидации", str(e))

    def get_habit_data(self):
        """Получает данные привычки с валидацией"""
        name = self.validate_habit_name(self.name_input.text())

        return {
            "name": name,
            "type": "good" if self.good_radio.isChecked() else "bad",
            "description": self.desc_input.toPlainText().strip(),
            "goal": self.goal_input.value(),
            "progress": 0,
            "record": 0
        }


class EditHabitDialog(QDialog):
    def __init__(self, habit_data, parent=None):
        super().__init__(parent)
        self.habit_data = habit_data
        self.original_name = habit_data["name"]
        self.setup_ui()
        self.load_habit_data()

    def setup_ui(self):
        self.setWindowTitle("Редактировать привычку")
        self.setFixedSize(600, 600)

        layout = QVBoxLayout()

        # Название привычки
        name_layout = QVBoxLayout()
        name_label = QLabel("Название привычки:")
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Введите название привычки (только буквы, минимум 2 символа)")
        name_layout.addWidget(name_label)
        name_layout.addWidget(self.name_input)

        # Тип привычки
        type_layout = QVBoxLayout()
        type_label = QLabel("Тип привычки:")
        self.good_radio = QRadioButton("Хорошая привычка")
        self.bad_radio = QRadioButton("Плохая привычка")

        type_layout.addWidget(type_label)
        type_layout.addWidget(self.good_radio)
        type_layout.addWidget(self.bad_radio)

        # Описание
        desc_layout = QVBoxLayout()
        desc_label = QLabel("Описание:")
        self.desc_input = QTextEdit()
        self.desc_input.setMaximumHeight(100)

        desc_layout.addWidget(desc_label)
        desc_layout.addWidget(self.desc_input)

        # Прогресс и цели
        progress_layout = QFormLayout()

        self.goal_input = QSpinBox()
        self.goal_input.setRange(1, 3650)
        self.goal_input.setSuffix(" дней")

        self.progress_input = QSpinBox()
        self.progress_input.setRange(0, 10000)
        self.progress_input.setSuffix(" дней")

        self.record_input = QSpinBox()
        self.record_input.setRange(0, 10000)
        self.record_input.setSuffix(" дней")

        progress_layout.addRow("Цель (дней):", self.goal_input)
        progress_layout.addRow("Текущий прогресс:", self.progress_input)
        progress_layout.addRow("Рекорд:", self.record_input)

        # Кнопки управления прогрессом
        progress_buttons_layout = QHBoxLayout()
        self.increase_button = QPushButton("+1 день")
        self.reset_button = QPushButton("Сбросить прогресс")

        self.increase_button.setStyleSheet("background-color: #2196F3; color: white;")
        self.reset_button.setStyleSheet("background-color: #FF9800; color: white;")

        progress_buttons_layout.addWidget(self.increase_button)
        progress_buttons_layout.addWidget(self.reset_button)

        # Кнопки действий
        button_layout = QHBoxLayout()
        self.save_button = QPushButton("Сохранить")
        self.delete_button = QPushButton("Удалить привычку")
        self.cancel_button = QPushButton("Отмена")

        self.save_button.setStyleSheet("background-color: #4CAF50; color: white; padding: 10px;")
        self.delete_button.setStyleSheet("background-color: #f44336; color: white; padding: 10px;")
        self.cancel_button.setStyleSheet("background-color: #9E9E9E; color: white; padding: 10px;")

        button_layout.addWidget(self.save_button)
        button_layout.addWidget(self.delete_button)
        button_layout.addWidget(self.cancel_button)

        # Добавляем все в основной layout
        layout.addLayout(name_layout)
        layout.addLayout(type_layout)
        layout.addLayout(desc_layout)
        layout.addLayout(progress_layout)
        layout.addLayout(progress_buttons_layout)
        layout.addLayout(button_layout)

        self.setLayout(layout)

        # Подключаем сигналы
        self.save_button.clicked.connect(self.validate_and_accept)
        self.delete_button.clicked.connect(self.delete_habit)
        self.cancel_button.clicked.connect(self.reject)
        self.increase_button.clicked.connect(self.increase_progress)
        self.reset_button.clicked.connect(self.reset_progress)

        # Валидация прогресса
        self.progress_input.valueChanged.connect(self.validate_progress)

    def load_habit_data(self):
        self.name_input.setText(self.habit_data["name"])

        if self.habit_data["type"] == "good":
            self.good_radio.setChecked(True)
        else:
            self.bad_radio.setChecked(True)

        self.desc_input.setPlainText(self.habit_data["description"])
        self.goal_input.setValue(self.habit_data["goal"])
        self.progress_input.setValue(self.habit_data["progress"])
        self.record_input.setValue(self.habit_data["record"])

    def validate_habit_name(self, name):
        """Валидация названия привычки"""
        name = name.strip()

        # Проверка на пустое название
        if not name:
            raise InvalidHabitNameError(name, "Название не может быть пустым")

        # Проверка на одну букву
        if len(name) == 1:
            raise InvalidHabitNameError(name, "Название должно содержать минимум 2 символа")

        # Проверка на наличие цифр
        if re.search(r'\d', name):
            raise InvalidHabitNameError(name, "Название не должно содержать цифры")

        # Проверка на специальные символы (кроме пробелов и дефисов)
        if not re.match(r'^[a-zA-Zа-яА-ЯёЁ\s\-]+$', name):
            raise InvalidHabitNameError(name, "Название должно содержать только буквы, пробелы и дефисы")

        return name

    def validate_progress(self):
        """Валидация прогресса"""
        progress = self.progress_input.value()
        goal = self.goal_input.value()

        # Проверка на отрицательный прогресс
        if progress < 0:
            raise NegativeProgressError(progress)

        # Проверка, не превышает ли прогресс цель (предупреждение)
        if progress > goal:
            # Автоматически увеличиваем цель
            self.goal_input.setValue(progress)

    def validate_and_accept(self):
        """Валидация и принятие диалога"""
        try:
            # Валидация названия
            self.validate_habit_name(self.name_input.text())

            # Валидация прогресса
            self.validate_progress()

            self.accept()
        except HabitTrackerException as e:
            QMessageBox.warning(self, "Ошибка валидации", str(e))

    def get_updated_data(self):
        return {
            "name": self.name_input.text().strip(),
            "type": "good" if self.good_radio.isChecked() else "bad",
            "description": self.desc_input.toPlainText().strip(),
            "goal": self.goal_input.value(),
            "progress": self.progress_input.value(),
            "record": self.record_input.value()
        }

    def increase_progress(self):
        try:
            current = self.progress_input.value()
            goal = self.goal_input.value()

            # Проверка, не достигнута ли уже цель
            if current >= goal:
                raise GoalAlreadyAchievedError(self.habit_data["name"], current, goal)

            self.progress_input.setValue(current + 1)

            # Обновляем рекорд если нужно
            if current + 1 > self.record_input.value():
                self.record_input.setValue(current + 1)

        except GoalAlreadyAchievedError as e:
            QMessageBox.information(self, "Цель достигнута", str(e))

    def reset_progress(self):
        reply = QMessageBox.question(self, "Сброс прогресса",
                                     "Вы уверены, что хотите сбросить прогресс?",
                                     QMessageBox.Yes | QMessageBox.No)

        if reply == QMessageBox.Yes:
            self.progress_input.setValue(0)

    def delete_habit(self):
        self.done(2)  # Возвращаем специальный код для удаления


class HabitWidget(QWidget):
    edit_requested = pyqtSignal(dict)

    def __init__(self, habit_data, parent_window=None):
        super().__init__()
        self.habit_data = habit_data
        self.parent_window = parent_window
        self.setup_ui()

    def setup_ui(self):
        self.setFixedHeight(120)
        # Убираем фиксированные стили, они будут применяться динамически
        self.setStyleSheet("")

        layout = QVBoxLayout()

        # Верхняя строка с названием и типом
        top_layout = QHBoxLayout()

        self.name_label = QLabel(self.habit_data["name"])  # Делаем атрибутом
        self.name_label.setFont(QFont("Arial", 12, QFont.Bold))

        type_text = "✓ Хорошая" if self.habit_data["type"] == "good" else "✗ Плохая"
        self.type_label = QLabel(type_text)  # Делаем атрибутом

        top_layout.addWidget(self.name_label)
        top_layout.addStretch()
        top_layout.addWidget(self.type_label)

        # Прогресс бар
        progress_percent = (self.habit_data["progress"] / self.habit_data["goal"]) * 100 if self.habit_data[
                                                                                                "goal"] > 0 else 0
        self.progress_bar = QProgressBar()  # Делаем атрибутом
        self.progress_bar.setValue(int(progress_percent))
        self.progress_bar.setFormat(f"{self.habit_data['progress']}/{self.habit_data['goal']} дней")

        # Отображаем сообщение о достижении цели
        if self.habit_data["progress"] >= self.habit_data["goal"]:
            self.progress_bar.setStyleSheet("QProgressBar::chunk { background-color: #4CAF50; }")

        # Статистика
        stats_layout = QHBoxLayout()
        self.progress_label = QLabel(f"Прогресс: {self.habit_data['progress']} дней")  # Делаем атрибутом
        self.record_label = QLabel(f"Рекорд: {self.habit_data['record']} дней")  # Делаем атрибутом

        # Отображаем достижение цели
        if self.habit_data["progress"] >= self.habit_data["goal"]:
            self.goal_label = QLabel("🎉 Цель достигнута!")  # Делаем атрибутом
            self.goal_label.setStyleSheet("color: #4CAF50; font-weight: bold;")
            stats_layout.addWidget(self.goal_label)

        stats_layout.addWidget(self.progress_label)
        stats_layout.addStretch()
        stats_layout.addWidget(self.record_label)

        # Добавляем все в основной layout
        layout.addLayout(top_layout)
        layout.addWidget(self.progress_bar)
        layout.addLayout(stats_layout)

        self.setLayout(layout)

        # Применяем стили текущей темы
        self.apply_theme_styles()

    def apply_theme_styles(self):
        """Применение стилей текущей темы"""
        # Проверяем, есть ли родительское окно и текущая тема
        theme = "light"  # По умолчанию

        if self.parent_window and hasattr(self.parent_window, 'current_theme'):
            theme = self.parent_window.current_theme

        if theme == "dark":
            # Темная тема для HabitWidget
            self.setStyleSheet("""
                QWidget {
                    background-color: #333333;
                    border: 1px solid #444444;
                    border-radius: 8px;
                    margin: 5px;
                }
                QWidget:hover {
                    background-color: #3a3a3a;
                }
            """)

            # Обновляем цвет текста для темной темы
            self.name_label.setStyleSheet("color: #e0e0e0;")
            self.progress_label.setStyleSheet("color: #b0b0b0;")
            self.record_label.setStyleSheet("color: #b0b0b0;")

            # Для типа привычки
            if self.habit_data["type"] == "good":
                self.type_label.setStyleSheet("color: #4CAF50;")
            else:
                self.type_label.setStyleSheet("color: #f44336;")

        else:
            # Светлая тема для HabitWidget
            self.setStyleSheet("""
                QWidget {
                    background-color: white;
                    border: 1px solid #ddd;
                    border-radius: 8px;
                    margin: 5px;
                }
                QWidget:hover {
                    background-color: #f5f5f5;
                }
            """)

            # Сбрасываем стили текста для светлой темы
            self.name_label.setStyleSheet("color: #333333;")
            self.progress_label.setStyleSheet("color: #666666;")
            self.record_label.setStyleSheet("color: #666666;")

            # Для типа привычки
            if self.habit_data["type"] == "good":
                self.type_label.setStyleSheet("color: #4CAF50;")
            else:
                self.type_label.setStyleSheet("color: #f44336;")

    def mouseDoubleClickEvent(self, event):
        self.edit_requested.emit(self.habit_data)


class HabitTracker(QMainWindow):
    def __init__(self):
        super().__init__()
        self.habits = []
        self.current_theme = self.load_theme_preference()
        self.load_habits()
        self.setup_ui()

    def save_daily_log(self):
        """Сохранение дневного отчета в текстовый файл"""
        try:
            today = datetime.now().strftime("%Y-%m-%d")
            filename = f"habit_log_{today}.txt"

            with open(filename, 'w', encoding='utf-8') as f:
                f.write(f"ОТЧЕТ О ПРИВЫЧКАХ - {today}\n")
                f.write("=" * 50 + "\n\n")

                completed = []
                in_progress = []

                for habit in self.habits:
                    if habit['progress'] >= habit['goal']:
                        completed.append(habit)
                    else:
                        in_progress.append(habit)

                f.write("ВЫПОЛНЕННЫЕ ЦЕЛИ:\n")
                for habit in completed:
                    f.write(f"- {habit['name']}: {habit['progress']}/{habit['goal']} дней\n")

                f.write("\nЦЕЛИ В РАБОТЕ:\n")
                for habit in in_progress:
                    progress_percent = (habit['progress'] / habit['goal']) * 100
                    f.write(f"- {habit['name']}: {habit['progress']}/{habit['goal']} дней ({progress_percent:.1f}%)\n")

                f.write(f"\nОбщий прогресс: {len(completed)}/{len(self.habits)} целей достигнуто\n")

            QMessageBox.information(self, "Лог сохранен", f"Дневной отчет сохранен в {filename}")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить лог: {str(e)}")

    def add_motivational_note(self):
        """Добавление мотивационной записи в лог"""
        text, ok = QInputDialog.getMultiLineText(self, "Мотивационная запись",
                                                 "Добавьте мотивационную запись или заметки:")
        if ok and text:
            try:
                with open(f"motivation_notes.txt", 'a', encoding='utf-8') as f:
                    f.write(f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M')}]\n")
                    f.write(f"{text}\n")
                    f.write("-" * 40 + "\n")

                QMessageBox.information(self, "Запись добавлена", "Мотивационная запись успешно сохранена")
            except Exception as e:
                QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить запись: {str(e)}")

    def generate_weekly_report(self):
        """Генерация недельного отчета"""
        try:
            # Находим начало недели
            today = datetime.now()
            start_of_week = today - timedelta(days=today.weekday())

            filename = f"weekly_report_{start_of_week.strftime('%Y-%m-%d')}.txt"

            with open(filename, 'w', encoding='utf-8') as f:
                f.write(f"НЕДЕЛЬНЫЙ ОТЧЕТ ПО ПРИВЫЧКАМ\n")
                f.write(f"Неделя с {start_of_week.strftime('%d.%m.%Y')} по {today.strftime('%d.%m.%Y')}\n")
                f.write("=" * 60 + "\n\n")

                total_habits = len(self.habits)
                completed_habits = sum(1 for h in self.habits if h['progress'] >= h['goal'])
                completion_rate = (completed_habits / total_habits) * 100 if total_habits > 0 else 0

                f.write(f"ОБЩАЯ СТАТИСТИКА:\n")
                f.write(f"- Всего привычек: {total_habits}\n")
                f.write(f"- Выполненных целей: {completed_habits}\n")
                f.write(f"- Процент выполнения: {completion_rate:.1f}%\n\n")

                f.write("ДЕТАЛЬНЫЙ ПРОГРЕСС:\n")
                for habit in self.habits:
                    status = "✅ ВЫПОЛНЕНО" if habit['progress'] >= habit['goal'] else "🔄 В ПРОЦЕССЕ"
                    f.write(f"- {habit['name']}: {habit['progress']}/{habit['goal']} дней {status}\n")

            QMessageBox.information(self, "Отчет создан", f"Недельный отчет сохранен в {filename}")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось создать отчет: {str(e)}")

    def load_habits(self):
        if os.path.exists("habits.json"):
            try:
                with open("habits.json", "r", encoding="utf-8") as f:
                    self.habits = json.load(f)
            except:
                self.habits = []
        else:
            # Примеры привычек по умолчанию
            self.habits = [
                {"name": "Бег", "goal": 30, "progress": 0, "record": 0, "type": "good", "description": ""},
                {"name": "Соцсети", "goal": 21, "progress": 0, "record": 0, "type": "bad",
                 "description": "Чрезмерное времяпровождение в социальных сетях снижает продуктивность, ухудшает концентрацию внимания и может вызывать психологическую зависимость."},
                {"name": "Наркотики", "goal": 365, "progress": 0, "record": 0, "type": "bad", "description": ""},
                {"name": "Правильное питание", "goal": 30, "progress": 0, "record": 0, "type": "good",
                 "description": ""}
            ]
            self.save_habits()

    def save_habits(self):
        with open("habits.json", "w", encoding="utf-8") as f:
            json.dump(self.habits, f, ensure_ascii=False, indent=2)

    def export_to_csv(self):
        """Экспорт привычек в CSV файл"""
        try:
            with open('habits_export.csv', 'w', newline='', encoding='utf-8') as csvfile:
                fieldnames = ['name', 'type', 'description', 'goal', 'progress', 'record']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

                writer.writeheader()
                for habit in self.habits:
                    writer.writerow(habit)

            QMessageBox.information(self, "Экспорт завершен", "Данные успешно экспортированы в habits_export.csv")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка экспорта", f"Не удалось экспортировать данные: {str(e)}")

    def import_from_csv(self):
        """Импорт привычек из CSV файла"""
        try:
            filename, _ = QFileDialog.getOpenFileName(self, "Выберите CSV файл", "", "CSV Files (*.csv)")
            if filename:
                with open(filename, 'r', encoding='utf-8') as csvfile:
                    reader = csv.DictReader(csvfile)
                    imported_habits = []

                    for row in reader:
                        # Преобразуем числовые значения
                        row['goal'] = int(row['goal'])
                        row['progress'] = int(row['progress'])
                        row['record'] = int(row['record'])
                        imported_habits.append(row)

                    # Добавляем импортированные привычки
                    self.habits.extend(imported_habits)
                    self.save_habits()
                    self.update_habits_list()
                    self.update_habits_table()

                    QMessageBox.information(self, "Импорт завершен",
                                            f"Успешно импортировано {len(imported_habits)} привычек")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка импорта", f"Не удалось импортировать данные: {str(e)}")

    def check_duplicate_habit(self, name, exclude_habit_name=None):
        """Проверяет, существует ли привычка с таким названием"""
        normalized_name = name.lower().strip()
        for habit in self.habits:
            # Если проверяем для существующей привычки, исключаем её саму из проверки
            if exclude_habit_name and habit["name"] == exclude_habit_name:
                continue
            if habit["name"].lower().strip() == normalized_name:
                raise DuplicateHabitError(name)

    def setup_ui(self):
        self.setWindowTitle("Мой Трекер Привычек")
        self.setGeometry(100, 100, 1000, 800)
        self.statusBar().showMessage("Готово")
        central_widget = QWidget()
        central_widget.setObjectName("centralWidget")
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout()

        # Создаем вкладки
        self.tabs = QTabWidget()

        # Первая вкладка - основной интерфейс
        self.main_tab = QWidget()
        self.setup_main_tab()

        # Вторая вкладка - таблица привычек
        self.table_tab = QWidget()
        self.setup_table_tab()

        self.tabs.addTab(self.main_tab, "Основной вид")
        self.tabs.addTab(self.table_tab, "Таблица привычек")

        self.chart_tab = QWidget()
        self.setup_chart_tab()

        self.tabs.addTab(self.main_tab, "🏠 Основной вид")
        self.tabs.addTab(self.table_tab, "📋 Таблица привычек")
        self.tabs.addTab(self.chart_tab, "📈 Графики прогресса")

        main_layout.addWidget(self.tabs)
        central_widget.setLayout(main_layout)

        self.update_habits_list()
        self.update_habits_table()
        self.setup_theme_controls()
        self.apply_theme(self.current_theme)
        if hasattr(self, 'update_quick_habit_combo'):
            self.update_quick_habit_combo()

    def setup_chart_tab(self):
        """Настройка вкладки с графиками"""
        layout = QVBoxLayout()

        # Если нет привычек, показываем сообщение
        if not self.habits:
            no_data_label = QLabel("📊 Добавьте привычки, чтобы увидеть графики прогресса")
            no_data_label.setAlignment(Qt.AlignCenter)
            no_data_label.setFont(QFont("Arial", 14))
            no_data_label.setStyleSheet("padding: 50px; color: #666;")
            layout.addWidget(no_data_label)
        else:
            # Создаем виджет с графиками
            self.chart_widget = HabitChartWidget(self.habits)
            layout.addWidget(self.chart_widget)

        self.chart_tab.setLayout(layout)

    def update_charts(self):
        """Обновление графиков прогресса"""
        if hasattr(self, 'chart_widget'):
            self.chart_widget.habits_data = self.habits
            self.chart_widget.update_chart()

    def setup_theme_controls(self):
        """Настройка элементов управления темой"""
        # Создаем тулбар для тем (или добавляем в существующий)
        theme_toolbar = self.addToolBar("Тема")

        # Кнопка светлой темы
        self.light_theme_action = QAction("☀ Светлая", self)
        self.light_theme_action.triggered.connect(lambda: self.apply_theme("light"))
        theme_toolbar.addAction(self.light_theme_action)

        # Кнопка темной темы
        self.dark_theme_action = QAction("🌙 Темная", self)
        self.dark_theme_action.triggered.connect(lambda: self.apply_theme("dark"))
        theme_toolbar.addAction(self.dark_theme_action)

        # Разделитель
        theme_toolbar.addSeparator()

        # Кнопка переключения темы
        self.toggle_theme_action = QAction("🎨 Сменить тему", self)
        self.toggle_theme_action.triggered.connect(self.toggle_theme)
        theme_toolbar.addAction(self.toggle_theme_action)

    def apply_theme(self, theme_name):
        """Применение выбранной темы"""
        self.current_theme = theme_name

        if theme_name == "light":
            self.set_light_theme()
        elif theme_name == "dark":
            self.set_dark_theme()

        # Обновляем стили всех виджетов привычек
        self.update_all_habit_widgets_styles()

        self.update_theme_buttons()
        self.save_theme_preference()

    def toggle_theme(self):
        """Переключение между светлой и темной темой"""
        if self.current_theme == "light":
            self.apply_theme("dark")
        else:
            self.apply_theme("light")

    def set_light_theme(self):
        """Установка светлой темы"""
        light_theme = """
        /* Основные стили */
        QMainWindow {
            background-color: #f5f5f5;
            color: #333333;
        }

        /* Центральный виджет */
        QWidget#centralWidget {
            background-color: #f5f5f5;
        }

        /* Виджеты */
        QWidget {
            background-color: #ffffff;
            color: #333333;
            font-family: 'Segoe UI', Arial, sans-serif;
        }

        /* === ВАЖНО: Стили для списка привычек === */
        QListWidget {
            background-color: white;
            border: 1px solid #dddddd;
            border-radius: 4px;
            color: #333333;
            outline: none;
        }

        /* Элемент списка */
        QListWidget::item {
            background-color: transparent;
            border: none;
            padding: 0;
            margin: 0;
        }

        /* Элемент списка при наведении */
        QListWidget::item:hover {
            background-color: transparent;
        }

        /* Элемент списка при выборе */
        QListWidget::item:selected {
            background-color: transparent;
            border: none;
        }

        /* Элемент списка при активном фокусе */
        QListWidget::item:focus {
            outline: none;
            border: none;
            background-color: transparent;
        }

        /* Альтернативный цвет строк */
        QListWidget::item:alternate {
            background-color: transparent;
        }

        /* === Конец стилей для списка === */

        /* Кнопки */
        QPushButton {
            background-color: #4CAF50;
            color: white;
            border: none;
            padding: 8px 16px;
            border-radius: 4px;
            font-weight: bold;
        }

        QPushButton:hover {
            background-color: #45a049;
        }

        QPushButton:pressed {
            background-color: #3d8b40;
        }

        /* Таблицы */
        QTableWidget {
            background-color: white;
            alternate-background-color: #f8f8f8;
            gridline-color: #dddddd;
            border: 1px solid #cccccc;
            border-radius: 4px;
            color: #333333;
        }

        QTableWidget::item {
            color: #333333;
        }

        QHeaderView::section {
            background-color: #e0e0e0;
            color: #333333;
            padding: 8px;
            border: 1px solid #cccccc;
            font-weight: bold;
        }

        /* Прогресс-бар */
        QProgressBar {
            border: 1px solid #cccccc;
            border-radius: 4px;
            text-align: center;
            background-color: #f0f0f0;
            color: #333333;
        }

        QProgressBar::chunk {
            background-color: #4CAF50;
            border-radius: 3px;
        }

        /* Поля ввода */
        QLineEdit, QTextEdit {
            background-color: white;
            color: #333333;
            border: 1px solid #cccccc;
            border-radius: 4px;
            padding: 6px;
            selection-background-color: #4CAF50;
        }

        QLineEdit:focus, QTextEdit:focus {
            border: 2px solid #4CAF50;
        }

        /* Вкладки */
        QTabWidget::pane {
            border: 1px solid #cccccc;
            background-color: white;
        }

        QTabBar::tab {
            background-color: #e0e0e0;
            color: #333333;
            padding: 8px 16px;
            margin-right: 2px;
            border: 1px solid #cccccc;
            border-bottom: none;
            border-top-left-radius: 4px;
            border-top-right-radius: 4px;
        }

        QTabBar::tab:selected {
            background-color: white;
            color: #4CAF50;
            font-weight: bold;
            border-bottom: 1px solid white;
        }

        QTabBar::tab:hover {
            background-color: #d0d0d0;
        }

        /* Диалоги */
        QDialog {
            background-color: white;
            color: #333333;
        }

        QDialog QLabel {
            color: #333333;
        }

        /* Метки */
        QLabel {
            color: #333333;
        }

        /* Радиокнопки и чекбоксы */
        QRadioButton, QCheckBox {
            color: #333333;
        }
        """

        self.setStyleSheet(light_theme)

    def set_dark_theme(self):
        """Установка темной темы"""
        dark_theme = """
        /* Основные стили */
        QMainWindow {
            background-color: #1e1e1e;
            color: #e0e0e0;
        }

        /* Центральный виджет */
        QWidget#centralWidget {
            background-color: #1e1e1e;
        }

        /* Виджеты */
        QWidget {
            background-color: #2d2d2d;
            color: #e0e0e0;
            font-family: 'Segoe UI', Arial, sans-serif;
        }

        /* === ВАЖНО: Стили для списка привычек === */
        QListWidget {
            background-color: #2d2d2d;
            border: 1px solid #444444;
            border-radius: 4px;
            color: #e0e0e0;
            outline: none; /* Убираем стандартное выделение */
        }

        /* Элемент списка */
        QListWidget::item {
            background-color: transparent;
            border: none;
            padding: 0;
            margin: 0;
        }

        /* Элемент списка при наведении */
        QListWidget::item:hover {
            background-color: transparent; /* Убираем стандартное выделение при наведении */
        }

        /* Элемент списка при выборе */
        QListWidget::item:selected {
            background-color: transparent; /* Убираем стандартное выделение при выборе */
            border: none;
        }

        /* Элемент списка при активном фокусе */
        QListWidget::item:focus {
            outline: none;
            border: none;
            background-color: transparent;
        }

        /* Альтернативный цвет строк (если используется) */
        QListWidget::item:alternate {
            background-color: transparent;
        }

        /* === Конец стилей для списка === */

        /* Кнопки */
        QPushButton {
            background-color: #2196F3;
            color: white;
            border: none;
            padding: 8px 16px;
            border-radius: 4px;
            font-weight: bold;
        }

        QPushButton:hover {
            background-color: #1976D2;
        }

        QPushButton:pressed {
            background-color: #0D47A1;
        }

        /* Таблицы */
        QTableWidget {
            background-color: #333333;
            alternate-background-color: #2a2a2a;
            gridline-color: #444444;
            border: 1px solid #444444;
            border-radius: 4px;
            color: #e0e0e0;
        }

        QTableWidget::item {
            color: #e0e0e0;
            background-color: #333333;
        }

        QTableWidget::item:selected {
            background-color: #2196F3;
            color: white;
        }

        QHeaderView::section {
            background-color: #424242;
            color: #e0e0e0;
            padding: 8px;
            border: 1px solid #555555;
            font-weight: bold;
        }

        /* Прогресс-бар в таблице */
        QProgressBar {
            border: 1px solid #555555;
            border-radius: 4px;
            text-align: center;
            background-color: #2d2d2d;
            color: #e0e0e0;
        }

        QProgressBar::chunk {
            background-color: #4CAF50;
            border-radius: 3px;
        }

        /* Поля ввода */
        QLineEdit, QTextEdit {
            background-color: #333333;
            color: #e0e0e0;
            border: 1px solid #555555;
            border-radius: 4px;
            padding: 6px;
            selection-background-color: #2196F3;
        }

        QLineEdit:focus, QTextEdit:focus {
            border: 2px solid #2196F3;
        }

        /* Вкладки */
        QTabWidget::pane {
            border: 1px solid #444444;
            background-color: #2d2d2d;
        }

        QTabBar::tab {
            background-color: #424242;
            color: #b0b0b0;
            padding: 8px 16px;
            margin-right: 2px;
            border: 1px solid #555555;
            border-bottom: none;
            border-top-left-radius: 4px;
            border-top-right-radius: 4px;
        }

        QTabBar::tab:selected {
            background-color: #333333;
            color: #2196F3;
            font-weight: bold;
            border-bottom: 1px solid #333333;
        }

        QTabBar::tab:hover {
            background-color: #4a4a4a;
            color: #ffffff;
        }

        /* Диалоги */
        QDialog {
            background-color: #2d2d2d;
            color: #e0e0e0;
        }

        QDialog QLabel {
            color: #e0e0e0;
        }

        /* Полоса прокрутки */
        QScrollBar:vertical {
            background-color: #2d2d2d;
            width: 12px;
        }

        QScrollBar::handle:vertical {
            background-color: #555555;
            border-radius: 6px;
            min-height: 20px;
        }

        QScrollBar::handle:vertical:hover {
            background-color: #777777;
        }

        /* Сообщения */
        QMessageBox {
            background-color: #2d2d2d;
            color: #e0e0e0;
        }

        QMessageBox QLabel {
            color: #e0e0e0;
        }

        /* Подсказки */
        QToolTip {
            background-color: #424242;
            color: #e0e0e0;
            border: 1px solid #555555;
            border-radius: 4px;
            padding: 4px;
        }

        /* Метки */
        QLabel {
            color: #e0e0e0;
        }

        /* Группы */
        QGroupBox {
            border: 1px solid #555555;
            border-radius: 4px;
            margin-top: 1ex;
            padding-top: 10px;
            color: #e0e0e0;
            font-weight: bold;
        }

        QGroupBox::title {
            color: #e0e0e0;
            subcontrol-origin: margin;
            left: 10px;
            padding: 0 5px 0 5px;
        }

        /* Радиокнопки и чекбоксы */
        QRadioButton, QCheckBox {
            color: #e0e0e0;
        }

        /* Разделители */
        QFrame[frameShape="4"] {
            background-color: #555555;
            max-height: 1px;
        }
        """

        self.setStyleSheet(dark_theme)

    def save_theme_preference(self):
        """Сохранение выбранной темы в настройках"""
        try:
            settings = {
                'theme': self.current_theme,
                'last_updated': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }

            with open('theme_settings.json', 'w', encoding='utf-8') as f:
                json.dump(settings, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"Не удалось сохранить настройки темы: {e}")

    def load_theme_preference(self):
        """Загрузка сохраненной темы"""
        try:
            if os.path.exists('theme_settings.json'):
                with open('theme_settings.json', 'r', encoding='utf-8') as f:
                    settings = json.load(f)
                    theme = settings.get('theme', 'light')
                    return theme
        except Exception as e:
            print(f"Не удалось загрузить настройки темы: {e}")

        return "light"  # Тема по умолчанию

    def update_theme_buttons(self):
        """Обновление состояния кнопок тем"""
        # Обновляем визуальное состояние кнопок
        if self.current_theme == "light":
            self.light_theme_action.setEnabled(False)
            self.dark_theme_action.setEnabled(True)
        else:
            self.light_theme_action.setEnabled(True)
            self.dark_theme_action.setEnabled(False)
    def setup_main_tab(self):
        """Настройка основной вкладки"""
        layout = QVBoxLayout()
        report_layout = QHBoxLayout()

        # Заголовок
        title_label = QLabel("Мои привычки")
        title_label.setFont(QFont("Arial", 18, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("padding: 20px;")

        # Поиск
        search_layout = QHBoxLayout()
        search_label = QLabel("Поиск:")
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Введите название привычки...")

        search_layout.addWidget(search_label)
        search_layout.addWidget(self.search_input)

        # Сообщение о ненайденных привычках
        self.no_results_label = QLabel("Привычки не найдены")
        self.no_results_label.setAlignment(Qt.AlignCenter)
        self.no_results_label.setStyleSheet("color: #666; padding: 20px;")
        self.no_results_label.hide()

        self.daily_log_button = QPushButton("Дневной отчет")
        self.weekly_report_button = QPushButton("Недельный отчет")
        self.motivation_button = QPushButton("Добавить запись")

        self.daily_log_button.setStyleSheet("background-color: #FF9800; color: white; padding: 10px;")
        self.weekly_report_button.setStyleSheet("background-color: #795548; color: white; padding: 10px;")
        self.motivation_button.setStyleSheet("background-color: #607D8B; color: white; padding: 10px;")

        # Список привычек
        self.habits_list = QListWidget()
        self.habits_list.setAlternatingRowColors(True)

        # Кнопка добавления
        self.add_button = QPushButton("Добавить привычку")
        self.add_button.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                padding: 15px;
                font-size: 14px;
                border: none;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """)

        # Кнопки импорта/экспорта
        import_export_layout = QHBoxLayout()
        self.export_button = QPushButton("Экспорт в CSV")
        self.import_button = QPushButton("Импорт из CSV")

        self.export_button.setStyleSheet("background-color: #2196F3; color: white; padding: 10px;")
        self.import_button.setStyleSheet("background-color: #FF9800; color: white; padding: 10px;")

        import_export_layout.addWidget(self.export_button)
        import_export_layout.addWidget(self.import_button)

        report_layout.addWidget(self.daily_log_button)
        report_layout.addWidget(self.weekly_report_button)
        report_layout.addWidget(self.motivation_button)

        # Кнопки быстрого прогресса
        quick_progress_layout = QHBoxLayout()
        quick_progress_label = QLabel("Быстрый прогресс:")

        self.quick_habit_combo = QComboBox()
        self.quick_habit_combo.addItems([habit["name"] for habit in self.habits])

        self.quick_progress_button = QPushButton("+1 день")
        self.quick_progress_button.setStyleSheet("background-color: #2196F3; color: white;")
        self.quick_progress_button.clicked.connect(self.quick_add_progress)

        quick_progress_layout.addWidget(quick_progress_label)
        quick_progress_layout.addWidget(self.quick_habit_combo)
        quick_progress_layout.addWidget(self.quick_progress_button)

        # Добавляем все в layout
        layout.addWidget(title_label)
        layout.addLayout(search_layout)
        layout.addWidget(self.no_results_label)
        layout.addWidget(self.habits_list)
        layout.addWidget(self.add_button)
        layout.addLayout(import_export_layout)
        layout.addLayout(report_layout)
        layout.addLayout(quick_progress_layout)

        self.main_tab.setLayout(layout)

        # Подключаем сигналы
        self.add_button.clicked.connect(self.show_add_dialog)
        self.search_input.textChanged.connect(self.filter_habits)
        self.export_button.clicked.connect(self.export_to_csv)
        self.import_button.clicked.connect(self.import_from_csv)
        self.daily_log_button.clicked.connect(self.save_daily_log)
        self.weekly_report_button.clicked.connect(self.generate_weekly_report)
        self.motivation_button.clicked.connect(self.add_motivational_note)

    def quick_add_progress(self):
        """Быстрое добавление прогресса - тихое, без всплывающих окон"""
        habit_name = self.quick_habit_combo.currentText()
        if not habit_name:
            self.statusBar().showMessage("Выберите привычку для добавления прогресса", 2000)
            return

        success = self.add_daily_progress(habit_name)

        if self.quick_habit_combo.count() == 0 and self.habits:
            self.update_quick_habit_combo()

    def update_quick_habit_combo(self):
        """Обновление списка привычек в комбобоксе быстрого прогресса"""
        self.quick_habit_combo.clear()
        if self.habits:
            habit_names = [habit["name"] for habit in self.habits]
            self.quick_habit_combo.addItems(habit_names)
            # Выбираем первую привычку по умолчанию
            if habit_names:
                self.quick_habit_combo.setCurrentIndex(0)

    def export_binary_backup(self):
        """Экспорт полной резервной копии в бинарный файл"""
        try:
            with open('habits_backup.pkl', 'wb') as f:
                pickle.dump({
                    'habits': self.habits,
                    'export_date': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    'version': '1.0'
                }, f)
            QMessageBox.information(self, "Резервная копия", "Данные успешно сохранены в habits_backup.pkl")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось создать резервную копию: {str(e)}")

    def import_binary_backup(self):
        """Импорт данных из бинарной резервной копии"""
        try:
            filename, _ = QFileDialog.getOpenFileName(self, "Выберите файл резервной копии", "", "Backup Files (*.pkl)")
            if filename:
                with open(filename, 'rb') as f:
                    backup_data = pickle.load(f)

                self.habits = backup_data['habits']
                self.save_habits()
                self.update_habits_list()
                self.update_habits_table()
                QMessageBox.information(self, "Восстановление", "Данные успешно восстановлены из резервной копии")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось восстановить данные: {str(e)}")
    def setup_table_tab(self):
        """Настройка вкладки с таблицей"""
        backup_layout = QHBoxLayout()
        self.backup_button = QPushButton("Создать резервную копию")
        self.restore_button = QPushButton("Восстановить из копии")

        self.backup_button.setStyleSheet("background-color: #9C27B0; color: white; padding: 10px;")
        self.restore_button.setStyleSheet("background-color: #673AB7; color: white; padding: 10px;")

        backup_layout.addWidget(self.backup_button)
        backup_layout.addWidget(self.restore_button)

        layout = QVBoxLayout()
        layout.addLayout(backup_layout)
        # Заголовок
        title_label = QLabel("Таблица привычек")
        title_label.setFont(QFont("Arial", 16, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("padding: 15px;")

        # Таблица привычек
        self.habits_table = QTableWidget()
        self.habits_table.setColumnCount(6)
        self.habits_table.setHorizontalHeaderLabels(["Название", "Тип", "Описание", "Цель", "Прогресс", "Рекорд"])

        # Настройка таблицы
        header = self.habits_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)

        # Кнопки для работы с таблицей
        table_buttons_layout = QHBoxLayout()
        self.refresh_table_button = QPushButton("Обновить таблицу")
        self.export_table_button = QPushButton("Экспорт таблицы")

        self.refresh_table_button.setStyleSheet("background-color: #4CAF50; color: white; padding: 10px;")
        self.export_table_button.setStyleSheet("background-color: #2196F3; color: white; padding: 10px;")

        table_buttons_layout.addWidget(self.refresh_table_button)
        table_buttons_layout.addWidget(self.export_table_button)
        table_buttons_layout.addStretch()

        # Добавляем все в layout
        layout.addWidget(title_label)
        layout.addWidget(self.habits_table)
        layout.addLayout(table_buttons_layout)

        self.table_tab.setLayout(layout)

        # Подключаем сигналы
        self.refresh_table_button.clicked.connect(self.update_habits_table)
        self.export_table_button.clicked.connect(self.export_to_csv)

        # Подключить сигналы
        self.backup_button.clicked.connect(self.export_binary_backup)
        self.restore_button.clicked.connect(self.import_binary_backup)

    def update_habits_list(self):
        self.habits_list.clear()

        if self.current_theme == "dark":
            self.habits_list.setAlternatingRowColors(False)  # Отключаем для темной темы
        else:
            self.habits_list.setAlternatingRowColors(True)  # Включаем для светлой

        for habit in self.habits:
            try:
                habit_widget = HabitWidget(habit, self)  # Передаем self как parent_window
                item = QListWidgetItem(self.habits_list)
                item.setSizeHint(habit_widget.sizeHint())

                # Подключаем сигнал для редактирования
                habit_widget.edit_requested.connect(lambda data, h=habit: self.show_edit_dialog(h))

                self.habits_list.addItem(item)
                self.habits_list.setItemWidget(item, habit_widget)
            except Exception as e:
                print(f"Ошибка создания виджета привычки: {e}")
                continue

    def update_all_habit_widgets_styles(self):
        """Обновление стилей всех виджетов привычек"""
        for i in range(self.habits_list.count()):
            item = self.habits_list.item(i)
            widget = self.habits_list.itemWidget(item)
            if widget and hasattr(widget, 'apply_theme_styles'):
                widget.apply_theme_styles()

    def update_habits_table(self):
        """Обновление таблицы привычек"""
        self.habits_table.setRowCount(len(self.habits))

        for row, habit in enumerate(self.habits):
            # Название
            name_item = QTableWidgetItem(habit["name"])
            self.habits_table.setItem(row, 0, name_item)

            # Тип
            type_item = QTableWidgetItem("Хорошая" if habit["type"] == "good" else "Плохая")
            self.habits_table.setItem(row, 1, type_item)

            # Описание
            desc_item = QTableWidgetItem(habit["description"])
            self.habits_table.setItem(row, 2, desc_item)

            # Цель
            goal_item = QTableWidgetItem(str(habit["goal"]))
            self.habits_table.setItem(row, 3, goal_item)

            # Прогресс
            progress_item = QTableWidgetItem(str(habit["progress"]))
            self.habits_table.setItem(row, 4, progress_item)

            # Рекорд
            record_item = QTableWidgetItem(str(habit["record"]))
            self.habits_table.setItem(row, 5, record_item)

            # Подсветка достигнутых целей
            if habit["progress"] >= habit["goal"]:
                for col in range(6):
                    item = self.habits_table.item(row, col)
                    if item:
                        item.setBackground(QColor(200, 255, 200))  # Светло-зеленый

    def filter_habits(self):
        search_text = self.search_input.text().lower()
        found_any = False

        for i in range(self.habits_list.count()):
            item = self.habits_list.item(i)
            widget = self.habits_list.itemWidget(item)

            if search_text in widget.habit_data["name"].lower():
                item.setHidden(False)
                found_any = True
            else:
                item.setHidden(True)

        # Показываем сообщение, если ничего не найдено
        if search_text and not found_any:
            self.no_results_label.setText(f"Привычки по запросу '{search_text}' не найдены")
            self.no_results_label.show()
        else:
            self.no_results_label.hide()

    def show_add_dialog(self):
        dialog = AddHabitDialog(self)
        if dialog.exec_() == QDialog.Accepted:
            try:
                habit_data = dialog.get_habit_data()
                self.check_duplicate_habit(habit_data["name"])

                self.habits.append(habit_data)
                self.save_habits()
                self.update_habits_list()
                self.update_habits_table()
                self.update_quick_habit_combo()  # Обновляем комбобокс
                if hasattr(self, 'update_charts'):
                    self.update_charts()

                # Показываем в статусбаре вместо всплывающего окна
                self.statusBar().showMessage(f"✓ Привычка '{habit_data['name']}' добавлена", 3000)

            except Exception as e:
                self.statusBar().showMessage(f"Ошибка: {str(e)}", 3000)

    def show_edit_dialog(self, habit_data):
        # Находим индекс привычки в списке
        index = next((i for i, h in enumerate(self.habits) if h["name"] == habit_data["name"]), -1)

        if index == -1:
            QMessageBox.warning(self, "Ошибка", "Привычка не найдена")
            return

        dialog = EditHabitDialog(self.habits[index], self)
        result = dialog.exec_()

        if result == QDialog.Accepted:
            try:
                updated_data = dialog.get_updated_data()
                if updated_data["name"] != self.habits[index]["name"]:
                    self.check_duplicate_habit(updated_data["name"], self.habits[index]["name"])

                self.habits[index] = updated_data
                self.save_habits()
                self.update_habits_list()
                self.update_habits_table()
                self.update_quick_habit_combo()  # Обновляем комбобокс
                if hasattr(self, 'update_charts'):
                    self.update_charts()

                self.statusBar().showMessage(f"✓ Привычка '{updated_data['name']}' обновлена", 3000)

            except Exception as e:
                self.statusBar().showMessage(f"Ошибка: {str(e)}", 3000)

        elif result == 2:  # Удаление
            habit_name = self.habits[index]["name"]
            reply = QMessageBox.question(self, "Подтверждение",
                                         f"Вы уверены, что хотите удалить привычку '{habit_name}'?",
                                         QMessageBox.Yes | QMessageBox.No)

            if reply == QMessageBox.Yes:
                del self.habits[index]
                self.save_habits()
                self.update_habits_list()
                self.update_habits_table()
                self.update_quick_habit_combo()  # Обновляем комбобокс
                if hasattr(self, 'update_charts'):
                    self.update_charts()

                self.statusBar().showMessage(f"✓ Привычка '{habit_name}' удалена", 3000)

    def add_daily_progress(self, habit_name, progress=1):
        """Добавление ежедневного прогресса с сохранением истории"""
        try:
            # Находим привычку
            index = next((i for i, h in enumerate(self.habits) if h["name"] == habit_name), -1)
            if index == -1:
                # Можно показать статус в статусбаре вместо окна
                self.statusBar().showMessage(f"Привычка '{habit_name}' не найдена", 3000)
                return False

            # Проверяем, не достигнута ли уже цель
            current_progress = self.habits[index]["progress"]
            goal = self.habits[index]["goal"]

            if current_progress >= goal:
                # Показываем в статусбаре вместо всплывающего окна
                self.statusBar().showMessage(f"Цель привычки '{habit_name}' уже достигнута!", 3000)
                return False

            # Обновляем прогресс
            old_progress = self.habits[index]["progress"]
            self.habits[index]["progress"] += progress

            # Обновляем рекорд
            if self.habits[index]["progress"] > self.habits[index]["record"]:
                self.habits[index]["record"] = self.habits[index]["progress"]

            # Сохраняем в историю
            self.save_to_history(habit_name, old_progress, self.habits[index]["progress"])

            # Обновляем интерфейс
            self.save_habits()
            self.update_habits_list()
            self.update_habits_table()
            if hasattr(self, 'update_charts'):
                self.update_charts()

            # Показываем статус в статусбаре
            new_progress = self.habits[index]["progress"]
            self.statusBar().showMessage(f"✓ '{habit_name}': {new_progress}/{goal} дней (+{progress})", 2000)

            # Проверяем достижение цели
            if new_progress >= goal:
                self.statusBar().showMessage(f"🎉 Поздравляем! Цель '{habit_name}' достигнута!", 4000)

            return True

        except Exception as e:
            # Показываем ошибку в статусбаре
            self.statusBar().showMessage(f"Ошибка: {str(e)}", 3000)
            return False

    def save_to_history(self, habit_name, old_value, new_value):
        """Сохранение истории изменений в JSON"""
        try:
            history_file = "habits_history.json"

            if os.path.exists(history_file):
                with open(history_file, 'r', encoding='utf-8') as f:
                    history = json.load(f)
            else:
                history = []

            history.append({
                "habit": habit_name,
                "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "old_value": old_value,
                "new_value": new_value,
                "change": new_value - old_value
            })

            with open(history_file, 'w', encoding='utf-8') as f:
                json.dump(history, f, ensure_ascii=False, indent=2)

        except Exception as e:
            print(f"Не удалось сохранить историю: {e}")


class CustomNavigationToolbar(NavigationToolbar):
    """Кастомная панель инструментов без лишних кнопок"""

    # Определяем только нужные нам инструменты
    toolitems = [t for t in NavigationToolbar.toolitems if
                 t[0] in ('Home', 'Pan', 'Zoom', 'Save')]


class HabitChartWidget(QWidget):
    """Виджет для отображения графиков привычек с упрощенной панелью инструментов"""

    def __init__(self, habits_data, parent=None):
        super().__init__(parent)
        self.habits_data = habits_data
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout()

        # Заголовок
        title_label = QLabel("📈 Временной график привычек")
        title_label.setFont(QFont("Arial", 14, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("padding: 10px;")

        # Виджет для выбора временного периода
        period_layout = QHBoxLayout()
        period_label = QLabel("Период:")

        self.period_combo = QComboBox()
        self.period_combo.addItems(["Неделя", "Месяц", "3 месяца", "Год", "Все время"])
        self.period_combo.currentTextChanged.connect(self.update_chart)

        self.habit_combo = QComboBox()
        self.habit_combo.addItem("Все привычки")
        self.habit_combo.addItems([habit["name"] for habit in self.habits_data])
        self.habit_combo.currentTextChanged.connect(self.update_chart)

        # Кнопка обновления
        self.refresh_button = QPushButton("🔄 Обновить")
        self.refresh_button.clicked.connect(self.update_chart)

        period_layout.addWidget(period_label)
        period_layout.addWidget(self.period_combo)
        period_layout.addStretch()
        period_layout.addWidget(QLabel("Привычка:"))
        period_layout.addWidget(self.habit_combo)
        period_layout.addWidget(self.refresh_button)

        # Создаем фигуру matplotlib
        self.figure = Figure(figsize=(10, 6), dpi=80)
        self.canvas = FigureCanvas(self.figure)

        # Кастомная панель инструментов с ограниченными кнопками
        self.toolbar = CustomNavigationToolbar(self.canvas, self)

        # Добавляем все в layout
        layout.addWidget(title_label)
        layout.addLayout(period_layout)
        layout.addWidget(self.toolbar)
        layout.addWidget(self.canvas)

        self.setLayout(layout)

        # Создаем начальный график
        self.update_chart()

    def update_chart(self):
        """Обновление графика"""
        self.figure.clear()

        period = self.period_combo.currentText()
        selected_habit = self.habit_combo.currentText()

        # Фильтруем привычки
        if selected_habit == "Все привычки":
            habits_to_plot = self.habits_data
        else:
            habits_to_plot = [h for h in self.habits_data if h["name"] == selected_habit]

        if not habits_to_plot:
            ax = self.figure.add_subplot(111)
            ax.text(0.5, 0.5, 'Нет данных для отображения',
                    horizontalalignment='center', verticalalignment='center',
                    transform=ax.transAxes, fontsize=14)
            ax.set_axis_off()
            self.canvas.draw()
            return

        # Определяем количество подграфиков
        n_habits = len(habits_to_plot)
        if n_habits <= 3:
            rows, cols = n_habits, 1
        else:
            rows, cols = (n_habits + 1) // 2, 2

        # Создаем подграфики
        colors = ['#4CAF50', '#2196F3', '#FF9800', '#9C27B0', '#E91E63', '#00BCD4']

        for i, habit in enumerate(habits_to_plot, 1):
            ax = self.figure.add_subplot(rows, cols, i)
            self.plot_habit_progress(ax, habit, period, colors[(i - 1) % len(colors)])

        self.figure.tight_layout()
        self.canvas.draw()

    def plot_habit_progress(self, ax, habit, period, color):
        """Отрисовка прогресса одной привычки"""
        habit_name = habit["name"]
        progress = habit["progress"]
        goal = habit["goal"]
        habit_type = habit["type"]

        # Определяем временной период
        end_date = datetime.now()

        if period == "Неделя":
            start_date = end_date - timedelta(days=7)
            days_range = 7
        elif period == "Месяц":
            start_date = end_date - timedelta(days=30)
            days_range = 30
        elif period == "3 месяца":
            start_date = end_date - timedelta(days=90)
            days_range = 90
        elif period == "Год":
            start_date = end_date - timedelta(days=365)
            days_range = 365
        else:  # "Все время"
            start_date = end_date - timedelta(days=max(365, goal))
            days_range = max(365, goal)

        # Генерируем даты
        dates = [start_date + timedelta(days=i) for i in range(days_range)]

        # Создаем симулированные данные
        if goal > 0:
            # Линейный прогресс с небольшими случайными отклонениями
            daily_increment = progress / days_range
            base_progress = np.linspace(0, progress, days_range)
            # Добавляем небольшие случайные колебания
            random_walk = np.cumsum(np.random.normal(0, 0.05, days_range))
            cumulative_progress = base_progress + random_walk * progress * 0.1
            cumulative_progress = np.maximum(cumulative_progress, 0)
            cumulative_progress = np.minimum(cumulative_progress, progress * 1.1)
        else:
            cumulative_progress = np.zeros(days_range)

        # Отрисовываем график
        ax.plot(dates, cumulative_progress, color=color, linewidth=2, label='Прогресс')

        # Целевая линия (если есть цель)
        if goal > 0:
            ax.axhline(y=goal, color='orange', linestyle='--', alpha=0.7,
                       label=f'Цель: {goal} дней')

            # Текущий прогресс
            ax.axhline(y=progress, color='red', linestyle=':', alpha=0.5,
                       label=f'Текущий: {progress} дней')

        # Текущий день
        ax.axvline(x=end_date, color='gray', linestyle=':', alpha=0.3)

        # Настройки графика
        ax.set_title(f"{habit_name} ({'Хорошая' if habit_type == 'good' else 'Плохая'})",
                     fontsize=11, fontweight='bold')
        ax.set_xlabel("Дата")
        ax.set_ylabel("Прогресс (дни)")

        # Форматирование дат
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%d.%m'))
        if days_range > 60:
            ax.xaxis.set_major_locator(mdates.WeekdayLocator(interval=2))
        else:
            ax.xaxis.set_major_locator(mdates.DayLocator(interval=max(1, days_range // 10)))

        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=9)

        # Автоматический поворот дат
        plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha='right')

        # Устанавливаем границы
        ax.set_ylim(bottom=0)

def main():
    app = QApplication(sys.argv)

    # Устанавливаем стиль приложения
    app.setStyleSheet("""
        QMainWindow {
            background-color: #f0f0f0;
        }
        QListWidget {
            border: 1px solid #ddd;
            border-radius: 5px;
            background-color: white;
        }
        QLineEdit {
            padding: 8px;
            border: 1px solid #ddd;
            border-radius: 4px;
        }
        QLineEdit:focus {
            border-color: #4CAF50;
        }
        QTableWidget {
            border: 1px solid #ddd;
            border-radius: 5px;
            background-color: white;
            gridline-color: #ddd;
        }
        QHeaderView::section {
            background-color: #f0f0f0;
            padding: 5px;
            border: 1px solid #ddd;
            font-weight: bold;
        }
        QTabWidget::pane {
            border: 1px solid #ddd;
            background-color: white;
        }
        QTabBar::tab {
            background-color: #e0e0e0;
            padding: 8px 16px;
            margin-right: 2px;
            border: 1px solid #ddd;
            border-bottom: none;
            border-top-left-radius: 4px;
            border-top-right-radius: 4px;
        }
        QTabBar::tab:selected {
            background-color: white;
            border-bottom: 1px solid white;
        }
    """)

    window = HabitTracker()
    window.show()

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()