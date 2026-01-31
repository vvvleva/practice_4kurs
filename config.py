"""
Конфигурация проекта
Только для обработки изображений
"""

import os
from pathlib import Path

# Базовые пути
BASE_DIR = Path(__file__).parent
OUTPUT_FOLDER = BASE_DIR / 'outputs'
DATABASE_FOLDER = BASE_DIR / 'database'
STATIC_FOLDER = BASE_DIR / 'static'
TEMPLATES_FOLDER = BASE_DIR / 'templates'

# Путь к основной модели
BASE_MODEL_PATH = BASE_DIR / 'yolo11n.pt'

# Пути для отчетов и данных (только изображения)
REPORTS_FOLDER = OUTPUT_FOLDER / 'reports'
IMAGES_FOLDER = OUTPUT_FOLDER / 'images'

# Создание директорий
for folder in [OUTPUT_FOLDER, DATABASE_FOLDER, 
               REPORTS_FOLDER, IMAGES_FOLDER]:
    folder.mkdir(exist_ok=True)

# Настройки Flask
class Config:
    # Базовые настройки
    SECRET_KEY = 'elephant-detection-secret-key-2024'
    
    # Пути к директориям
    OUTPUT_FOLDER = str(OUTPUT_FOLDER)
    DATABASE_PATH = str(DATABASE_FOLDER / 'requests.db')
    
    # Путь к модели
    BASE_MODEL_PATH = str(BASE_MODEL_PATH)
    
    # Пути для выходных данных (только отчеты и изображения)
    REPORTS_DIR = str(REPORTS_FOLDER)
    IMAGES_DIR = str(IMAGES_FOLDER)
    
    # Разрешенные расширения файлов (только изображения)
    ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'bmp'}
    MAX_CONTENT_LENGTH = 100 * 1024 * 1024  # 100MB максимальный размер
    
    # Настройки модели
    MODEL_PATH = str(BASE_MODEL_PATH)
    CONFIDENCE_THRESHOLD = 0.25
    IOU_THRESHOLD = 0.45
    
    @staticmethod
    def print_paths():
        """Выводит все пути для отладки"""
        print("\n" + "="*60)
        print("КОНФИГУРАЦИЯ ПРОЕКТА")
        print("="*60)
        print(f"Корневая директория: {BASE_DIR}")
        print(f"\nДиректории:")
        print(f"  Выходные данные: {OUTPUT_FOLDER}")
        print(f"  База данных: {DATABASE_FOLDER}")
        print(f"  Отчеты: {REPORTS_FOLDER}")
        print(f"  Изображения: {IMAGES_FOLDER}")
        print(f"\nФайлы:")
        print(f"  Основная модель: {BASE_MODEL_PATH}")
        print(f"  Существует: {'Да' if BASE_MODEL_PATH.exists() else 'Нет'}")
        print(f"\nПоддержка:")
        print(f"  Форматы изображений: {', '.join(Config.ALLOWED_IMAGE_EXTENSIONS)}")
        print("="*60)

# Выводим пути при импорте
Config.print_paths()