import sqlite3
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
from config import Config


class DatabaseManager:
    """Менеджер базы данных для сохранения истории запросов."""
    
    def __init__(self, db_path: str = Config.DATABASE_PATH):
        """
        Инициализация менеджера БД.
        
        Args:
            db_path: Путь к файлу базы данных
        """
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(exist_ok=True)
        self._init_database()
    
    def _init_database(self):
        """Инициализация таблиц базы данных."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Таблица запросов (только для изображений)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS requests (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    request_id TEXT UNIQUE NOT NULL,
                    filename TEXT NOT NULL,
                    upload_time TIMESTAMP NOT NULL,
                    processing_time REAL,
                    unique_elephants_count INTEGER,
                    status TEXT NOT NULL,
                    result_path TEXT,
                    statistics TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Таблица слонов (для детальной информации)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS elephants (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    request_id TEXT NOT NULL,
                    elephant_hash TEXT NOT NULL,
                    confidence REAL,
                    bbox TEXT,
                    area INTEGER,
                    FOREIGN KEY (request_id) REFERENCES requests (request_id)
                )
            ''')
            
            conn.commit()
    
    def save_request(
        self,
        request_id: str,
        filename: str,
        status: str = "pending"
    ) -> bool:
        """
        Сохраняет информацию о новом запросе.
        
        Args:
            request_id: Уникальный ID запроса
            filename: Имя файла
            status: Статус обработки
            
        Returns:
            Успешность операции
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute('''
                    INSERT INTO requests 
                    (request_id, filename, upload_time, status)
                    VALUES (?, ?, ?, ?)
                ''', (
                    request_id,
                    filename,
                    datetime.now().isoformat(),
                    status
                ))
                
                conn.commit()
                return True
                
        except sqlite3.Error as e:
            print(f"Ошибка сохранения запроса: {e}")
            return False
    
    def update_request(
        self,
        request_id: str,
        processing_time: float,
        unique_elephants_count: int,
        status: str,
        result_path: str,
        statistics: Dict
    ) -> bool:
        """
        Обновляет информацию о запросе после обработки.
        
        Args:
            request_id: ID запроса
            processing_time: Время обработки
            unique_elephants_count: Количество уникальных слонов
            status: Статус
            result_path: Путь к результату
            statistics: Статистика
            
        Returns:
            Успешность операции
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute('''
                    UPDATE requests 
                    SET processing_time = ?,
                        unique_elephants_count = ?,
                        status = ?,
                        result_path = ?,
                        statistics = ?
                    WHERE request_id = ?
                ''', (
                    processing_time,
                    unique_elephants_count,
                    status,
                    result_path,
                    json.dumps(statistics),
                    request_id
                ))
                
                conn.commit()
                return True
                
        except sqlite3.Error as e:
            print(f"Ошибка обновления запроса: {e}")
            return False
    
    def save_elephants_data(
        self,
        request_id: str,
        elephants_data: List[Dict]
    ) -> bool:
        """
        Сохраняет детальную информацию о слонах.
        
        Args:
            request_id: ID запроса
            elephants_data: Данные о слонах
            
        Returns:
            Успешность операции
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                for elephant in elephants_data:
                    cursor.execute('''
                        INSERT INTO elephants 
                        (request_id, elephant_hash, confidence, bbox, area)
                        VALUES (?, ?, ?, ?, ?)
                    ''', (
                        request_id,
                        elephant.get('hash', ''),
                        elephant.get('confidence'),
                        json.dumps(elephant.get('bbox', [])),
                        elephant.get('area')
                    ))
                
                conn.commit()
                return True
                
        except sqlite3.Error as e:
            print(f"Ошибка сохранения данных о слонах: {e}")
            return False
    
    def get_request(self, request_id: str) -> Optional[Dict]:
        """
        Получает информацию о запросе.
        
        Args:
            request_id: ID запроса
            
        Returns:
            Информация о запросе или None
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                
                cursor.execute('''
                    SELECT * FROM requests WHERE request_id = ?
                ''', (request_id,))
                
                row = cursor.fetchone()
                if row:
                    return dict(row)
                return None
                
        except sqlite3.Error as e:
            print(f"Ошибка получения запроса: {e}")
            return None
    
    def get_all_requests(
        self,
        limit: int = 100,
        offset: int = 0
    ) -> List[Dict]:
        """
        Получает список всех запросов.
        
        Args:
            limit: Максимальное количество записей
            offset: Смещение
            
        Returns:
            Список запросов
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                
                cursor.execute('''
                    SELECT * FROM requests 
                    ORDER BY created_at DESC 
                    LIMIT ? OFFSET ?
                ''', (limit, offset))
                
                rows = cursor.fetchall()
                return [dict(row) for row in rows]
                
        except sqlite3.Error as e:
            print(f"Ошибка получения списка запросов: {e}")
            return []
    
    def get_request_statistics(self) -> Dict:
        """
        Получает общую статистику по всем запросам.
        
        Returns:
            Словарь со статистикой
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Общая статистика
                cursor.execute('''
                    SELECT 
                        COUNT(*) as total_requests,
                        COUNT(CASE WHEN status = 'completed' THEN 1 END) as completed_requests,
                        COUNT(CASE WHEN status = 'failed' THEN 1 END) as failed_requests,
                        SUM(unique_elephants_count) as total_elephants_detected,
                        AVG(processing_time) as avg_processing_time
                    FROM requests
                    WHERE status = 'completed'
                ''')
                
                row = cursor.fetchone()
                
                return {
                    'total_requests': row[0] if row else 0,
                    'completed_requests': row[1] if row else 0,
                    'failed_requests': row[2] if row else 0,
                    'total_elephants_detected': row[3] if row else 0,
                    'avg_processing_time': row[4] if row else 0
                }
                
        except sqlite3.Error as e:
            print(f"Ошибка получения статистики: {e}")
            return {}
    
    def get_elephants_by_request(self, request_id: str) -> List[Dict]:
        """
        Получает детальную информацию о слонах для конкретного запроса.
        
        Args:
            request_id: ID запроса
            
        Returns:
            Список слонов
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                
                cursor.execute('''
                    SELECT * FROM elephants 
                    WHERE request_id = ?
                    ORDER BY confidence DESC
                ''', (request_id,))
                
                rows = cursor.fetchall()
                elephants = []
                for row in rows:
                    elephant = dict(row)
                    elephant['bbox'] = json.loads(elephant['bbox']) if elephant['bbox'] else []
                    elephants.append(elephant)
                
                return elephants
                
        except sqlite3.Error as e:
            print(f"Ошибка получения данных о слонах: {e}")
            return []
    
    def delete_request(self, request_id: str) -> bool:
        """
        Удаляет запрос и связанные данные о слонах.
        
        Args:
            request_id: ID запроса
            
        Returns:
            Успешность операции
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Удаляем данные о слонах
                cursor.execute('DELETE FROM elephants WHERE request_id = ?', (request_id,))
                
                # Удаляем запрос
                cursor.execute('DELETE FROM requests WHERE request_id = ?', (request_id,))
                
                conn.commit()
                return cursor.rowcount > 0
                
        except sqlite3.Error as e:
            print(f"Ошибка удаления запроса: {e}")
            return False
    
    def clear_all_requests(self) -> bool:
        """
        Очищает все данные из базы.
        
        Returns:
            Успешность операции
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Удаляем все данные о слонах
                cursor.execute('DELETE FROM elephants')
                
                # Удаляем все запросы
                cursor.execute('DELETE FROM requests')
                
                # Сбрасываем автоинкремент
                cursor.execute('DELETE FROM sqlite_sequence WHERE name IN ("requests", "elephants")')
                
                conn.commit()
                return True
                
        except sqlite3.Error as e:
            print(f"Ошибка очистки базы данных: {e}")
            return False