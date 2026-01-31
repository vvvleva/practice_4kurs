"""
Модуль детекции слонов с использованием YOLO
Только для обработки изображений
"""

import warnings
# Подавляем все warnings чтобы не мешали
warnings.filterwarnings('ignore')

import cv2
import numpy as np
from pathlib import Path
import time
import hashlib
from typing import List, Dict, Optional, Tuple
import sys

class ElephantDetector:
    """
    Класс для детекции и подсчета слонов с уникальной идентификацией.
    Поддерживается только обработка изображений.
    """
    
    def __init__(self, model_path: str = 'yolo11n.pt'):
        """
        Инициализация детектора.
        
        Args:
            model_path: Путь к модели YOLO
        """
        try:
            # Импортируем YOLO внутри try-except для обработки ошибок
            from ultralytics import YOLO
            
            # Проверяем существование файла модели
            if not Path(model_path).exists():
                print(f" Предупреждение: Модель {model_path} не найдена.")
                print("Пытаемся скачать модель автоматически...")
                # Пробуем скачать модель
                self.model = YOLO('yolo11n.pt')
            else:
                self.model = YOLO(model_path)
            
            self.class_names = self.model.names
            self.model_path = model_path
            
            # Определяем ID слона (20 для COCO)
            self.elephant_class_id = self._get_elephant_class_id()
            
            print(f" Модель загружена: {Path(model_path).name}")
            print(f"   Количество классов: {len(self.class_names)}")
            print(f"   ID слона: {self.elephant_class_id}")
            
            # Для трекинга уникальных слонов
            self.tracked_elephants = {}
            self.next_track_id = 1
            
            # Загружаем шрифт для кириллицы если доступен
            self._load_russian_font()
            
        except ImportError as e:
            print(f" Ошибка: Библиотека ultralytics не установлена")
            print(f"   Установите: pip install ultralytics")
            raise
        except Exception as e:
            print(f" Ошибка загрузки модели: {e}")
            raise
    
    def _load_russian_font(self):
        """Пытается загрузить шрифт с поддержкой кириллицы."""
        self.font_scale = 0.5
        self.font_thickness = 2
        
        # Пробуем разные шрифты для кириллицы
        try:
            # Проверяем доступность PIL
            from PIL import ImageFont, ImageDraw, Image
            self.use_pil_for_text = True
            
            # Пробуем найти русский шрифт
            font_paths = [
                'C:/Windows/Fonts/arial.ttf',  # Windows
                'C:/Windows/Fonts/tahoma.ttf',  # Windows
                '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',  # Linux
                '/System/Library/Fonts/Arial.ttf',  # Mac
            ]
            
            self.pil_font = None
            self.pil_Image = Image
            self.pil_ImageDraw = ImageDraw
            self.pil_ImageFont = ImageFont
            
            for font_path in font_paths:
                if Path(font_path).exists():
                    try:
                        self.pil_font = ImageFont.truetype(font_path, 20)
                        print(f"Загружен шрифт с поддержкой кириллицы: {font_path}")
                        break
                    except:
                        continue
            
            if self.pil_font is None:
                # Используем стандартный шрифт PIL
                self.pil_font = ImageFont.load_default()
                print("Используется стандартный шрифт PIL (может не поддерживать кириллицу)")
                
        except ImportError:
            # Если PIL не установлен, используем английские надписи
            self.use_pil_for_text = False
            print("PIL не установлен - будут использоваться английские надписи")
            print("Для поддержки кириллицы установите: pip install pillow")
        except Exception as e:
            self.use_pil_for_text = False
            print(f"Ошибка при загрузке PIL: {e}")
            print("Будут использоваться английские надписи")
    
    def _put_russian_text(self, image, text, position, font_scale=None, color=(255, 255, 255), thickness=None):
        """Добавляет русский текст на изображение с использованием PIL если возможно."""
        
        if not self.use_pil_for_text or self.pil_font is None:
            return self._put_english_text(image, text, position, font_scale, color, thickness)
        
        try:
            # Конвертируем OpenCV изображение в PIL
            image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            pil_image = self.pil_Image.fromarray(image_rgb)
            draw = self.pil_ImageDraw.Draw(pil_image)
            
            # Рисуем текст
            draw.text(position, text, font=self.pil_font, fill=color)
            
            # Конвертируем обратно в OpenCV
            return cv2.cvtColor(np.array(pil_image), cv2.COLOR_RGB2BGR)
        except Exception as e:
            # Если возникла ошибка, используем стандартный метод с английским текстом
            print(f"Ошибка при отрисовке русского текста: {e}")
            return self._put_english_text(image, text, position, font_scale, color, thickness)
    
    def _put_english_text(self, image, text, position, font_scale=None, color=(255, 255, 255), thickness=None):
        """Добавляет английский текст (ASCII) на изображение."""
        if font_scale is None:
            font_scale = self.font_scale
        if thickness is None:
            thickness = self.font_thickness
            
        cv2.putText(image, text, position, cv2.FONT_HERSHEY_SIMPLEX, 
                   font_scale, color, thickness)
        return image
    
    def _get_elephant_class_id(self) -> int:
        """Определяет ID класса 'слон' в модели."""
        # Ищем класс 'elephant' в названиях классов
        for class_id, class_name in self.class_names.items():
            if 'elephant' in class_name.lower():
                return class_id
        
        # Если не нашли, предполагаем что это COCO модель (ID=20)
        # или кастомная модель (ID=0)
        if len(self.class_names) >= 80:  # COCO имеет 80 классов
            return 20
        else:
            return 0
    
    def _calculate_bounding_box_hash(self, bbox: List[int], image_shape: Tuple) -> str:
        """
        Создает уникальный хэш для bounding box на основе его положения
        и размера относительно изображения.
        """
        x1, y1, x2, y2 = bbox
        img_h, img_w = image_shape[:2]
        
        # Нормализуем координаты
        norm_x = x1 / img_w
        norm_y = y1 / img_h
        norm_w = (x2 - x1) / img_w
        norm_h = (y2 - y1) / img_h
        
        # Создаем строку для хэширования
        bbox_str = f"{norm_x:.4f}_{norm_y:.4f}_{norm_w:.4f}_{norm_h:.4f}"
        
        # Хэшируем
        return hashlib.md5(bbox_str.encode()).hexdigest()[:8]
    
    def detect_unique_elephants_in_image(
        self,
        image_path: str,
        conf_threshold: float = 0.25,
        iou_threshold: float = 0.45,
        output_path: Optional[str] = None
    ) -> Dict:
        """
        Детекция уникальных слонов на изображении.
        
        Args:
            image_path: Путь к изображению
            conf_threshold: Порог уверенности
            iou_threshold: Порог IoU
            output_path: Путь для сохранения результата
            
        Returns:
            Словарь со статистикой
        """
        # Загружаем изображение
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError(f"Не удалось загрузить изображение: {image_path}")
        
        print(f" Обработка изображения: {Path(image_path).name}")
        print(f"   Размер: {img.shape[1]}x{img.shape[0]}")
        
        start_time = time.time()
        
        try:
            # Детекция
            results = self.model(
                img,
                conf=conf_threshold,
                iou=iou_threshold,
                verbose=False
            )[0]
            
            # Обрабатываем обнаружения
            detections = []
            unique_elephants = set()
            
            if hasattr(results, 'boxes') and results.boxes is not None:
                for box in results.boxes:
                    cls_id = int(box.cls[0])
                    conf = float(box.conf[0])
                    
                    # Фильтруем только слонов
                    if cls_id == self.elephant_class_id:
                        x1, y1, x2, y2 = map(int, box.xyxy[0])
                        
                        # Создаем уникальный хэш
                        elephant_hash = self._calculate_bounding_box_hash(
                            [x1, y1, x2, y2],
                            img.shape
                        )
                        
                        unique_elephants.add(elephant_hash)
                        
                        detections.append({
                            'bbox': [x1, y1, x2, y2],
                            'confidence': conf,
                            'class_id': cls_id,
                            'class_name': self.class_names.get(cls_id, 'elephant'),
                            'area': (x2 - x1) * (y2 - y1),
                            'hash': elephant_hash
                        })
                        
                        # Рисуем bounding box
                        color = (0, 255, 0)
                        cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)
                        
                        label = f"Elephant {conf:.2f}"
                        self._put_english_text(img, label, (x1, y1 - 10), 0.5, color, 2)
        
        except Exception as e:
            print(f" Ошибка детекции: {e}")
            detections = []
            unique_elephants = set()
        
        # Добавляем счетчик
        counter_text_ru = f"Уникальных слонов: {len(unique_elephants)}"
        counter_text_en = f"Unique elephants: {len(unique_elephants)}"
        
        if self.use_pil_for_text and self.pil_font is not None:
            img = self._put_russian_text(img, counter_text_ru, (20, 40), 1, (0, 0, 255), 2)
        else:
            self._put_english_text(img, counter_text_en, (20, 40), 1, (0, 0, 255), 2)
        
        # Добавляем информацию о файле
        info_text_ru = f"Файл: {Path(image_path).name}"
        info_text_en = f"File: {Path(image_path).name}"
        
        if self.use_pil_for_text and self.pil_font is not None:
            img = self._put_russian_text(img, info_text_ru, (20, 80), 0.7, (255, 255, 255), 2)
        else:
            self._put_english_text(img, info_text_en, (20, 80), 0.7, (255, 255, 255), 2)
        
        # Сохраняем результат если нужно
        if output_path:
            cv2.imwrite(output_path, img)
            print(f" Результат сохранен: {output_path}")
        
        processing_time = time.time() - start_time
        
        stats = {
            'image_file': Path(image_path).name,
            'unique_elephants_count': len(unique_elephants),
            'total_detections': len(detections),
            'processing_time': processing_time,
            'resolution': f"{img.shape[1]}x{img.shape[0]}",
            'output_image': output_path,
            'detections': detections
        }
        
        print(f" Обработка завершена. Уникальных слонов: {len(unique_elephants)}")
        
        return stats


# Тестирование
if __name__ == "__main__":
    print(" Тестирование детектора слонов")
    print("="*50)
    
    try:
        # Создаем детектор
        detector = ElephantDetector('yolo11n.pt')
        
        # Проверяем на тестовом изображении
        test_image = Path("test_image.jpg")
        if not test_image.exists():
            # Создаем тестовое изображение если его нет
            print("Создаю тестовое изображение...")
            img = np.ones((480, 640, 3), dtype=np.uint8) * 255
            cv2.rectangle(img, (200, 150), (400, 350), (150, 150, 150), -1)
            cv2.imwrite("test_image.jpg", img)
            print(" Тестовое изображение создано: test_image.jpg")
        
        # Тестируем детекцию на изображении
        print("\n Тест детекции на изображении:")
        result = detector.detect_unique_elephants_in_image("test_image.jpg", output_path="test_result.jpg")
        print(f"   Результат: {result['unique_elephants_count']} уникальных слонов")
        print(f"   Время обработки: {result['processing_time']:.2f} сек")
        
        print("\n Тестирование завершено успешно!")
        
    except Exception as e:
        print(f" Ошибка: {e}")
        print("\n Возможные решения:")
        print("1. Установите ultralytics: pip install ultralytics")
        print("2. Скачайте модель yolo11n.pt и поместите в папку проекта")
        print("3. Проверьте версии библиотек: pip list | findstr torch")