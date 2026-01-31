"""
Основное Flask приложение для веб-интерфейса детекции слонов
Поддерживает только обработку изображений с генерацией отчетов
"""

import os
import sys
import warnings
import uuid
import threading
import json
from datetime import datetime
from pathlib import Path
from flask import Flask, render_template, request, jsonify, send_file, send_from_directory
from werkzeug.utils import secure_filename

# Подавляем warnings от PyTorch/YOLO
warnings.filterwarnings('ignore', 
                       message='torch.utils._pytree._register_pytree_node is deprecated')

# Добавляем путь для импорта
sys.path.append(str(Path(__file__).parent))

# Конфигурация
class Config:
    SECRET_KEY = 'elephant-detection-secret-key-2024'
    BASE_DIR = Path(__file__).parent
    UPLOAD_FOLDER = BASE_DIR / 'uploads'
    OUTPUT_FOLDER = BASE_DIR / 'outputs'
    DATABASE_FOLDER = BASE_DIR / 'database'
    
    # Создаем директории
    for folder in [UPLOAD_FOLDER, OUTPUT_FOLDER, DATABASE_FOLDER]:
        folder.mkdir(exist_ok=True)
    
    MODEL_PATH = BASE_DIR / 'yolo11n.pt'
    CONFIDENCE_THRESHOLD = 0.25
    IOU_THRESHOLD = 0.45
    
    # Разрешенные расширения файлов (только изображения)
    ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'bmp'}

# Проверяем наличие модели
def check_model():
    """Проверяет наличие модели и скачивает если нужно"""
    if Config.MODEL_PATH.exists():
        size_mb = Config.MODEL_PATH.stat().st_size / (1024 * 1024)
        return True, f"Модель найдена ({size_mb:.1f} MB)"
    
    print("Модель yolo11n.pt не найдена!")
    print("\nСкачайте модель одним из способов:")
    print("1. Запустите: python download_model.py")
    print("2. Скачайте вручную:")
    print("   https://github.com/ultralytics/assets/releases/download/v0.0.0/yolo11n.pt")
    print("3. Поместите файл в папку проекта")
    
    return False, "Модель не найдена"

# Инициализация приложения
app = Flask(__name__)
app.config['SECRET_KEY'] = Config.SECRET_KEY
app.config['UPLOAD_FOLDER'] = str(Config.UPLOAD_FOLDER)
app.config['OUTPUT_FOLDER'] = str(Config.OUTPUT_FOLDER)
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100 MB max

# Проверяем модель
model_available, model_status = check_model()

# Инициализируем детектор только если модель есть
detector = None
if model_available:
    try:
        from elephant_detector import ElephantDetector
        detector = ElephantDetector(str(Config.MODEL_PATH))
        print("Детектор инициализирован")
    except Exception as e:
        print(f"Ошибка инициализации детектора: {e}")
        detector = None
else:
    print("Детектор не инициализирован - модель отсутствует")

# Загружаем базу данных из файла
def load_database():
    """Загружает базу данных из файла"""
    db_file = Config.DATABASE_FOLDER / 'requests.json'
    requests_db = {}
    
    if db_file.exists():
        try:
            with open(db_file, 'r', encoding='utf-8') as f:
                requests_db = json.load(f)
            print(f"Загружено {len(requests_db)} записей из базы данных")
        except Exception as e:
            print(f"Ошибка загрузки базы данных: {e}")
    
    return requests_db

def save_database(requests_db):
    """Сохраняет базу данных в файл"""
    db_file = Config.DATABASE_FOLDER / 'requests.json'
    try:
        with open(db_file, 'w', encoding='utf-8') as f:
            json.dump(requests_db, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Ошибка сохранения базы данных: {e}")

# Загружаем базу данных
requests_db = load_database()

def allowed_file(filename: str) -> bool:
    """
    Проверяет, разрешено ли расширение файла (только изображения).
    """
    if '.' not in filename:
        return False
    
    ext = filename.rsplit('.', 1)[1].lower()
    return ext in Config.ALLOWED_IMAGE_EXTENSIONS

def process_image_task(request_id: str, image_path: str):
    """Фоновая задача обработки изображения."""
    try:
        # Используем стандартный путь из конфигурации для сохранения результатов
        output_path = Config.OUTPUT_FOLDER / 'images' / f"result_{request_id}.jpg"
        
        # Создаем директорию если не существует
        output_path.parent.mkdir(exist_ok=True)
        
        if detector:
            stats = detector.detect_unique_elephants_in_image(
                str(image_path),
                conf_threshold=Config.CONFIDENCE_THRESHOLD,
                output_path=str(output_path)
            )
            
            # Обновляем запрос
            requests_db[request_id]['status'] = 'completed'
            requests_db[request_id]['unique_elephants_count'] = stats.get('unique_elephants_count', 0)
            requests_db[request_id]['processing_time'] = stats.get('processing_time', 0)
            requests_db[request_id]['output_path'] = str(output_path)
            requests_db[request_id]['statistics'] = stats
            
            save_database(requests_db)
            print(f"Обработка изображения завершена: {request_id}")
            print(f"Результат сохранен в: {output_path}")
        else:
            raise Exception("Детектор не инициализирован")
        
    except Exception as e:
        print(f"Ошибка обработки изображения: {e}")
        requests_db[request_id]['status'] = 'failed'
        requests_db[request_id]['error'] = str(e)
        save_database(requests_db)

# Маршруты
@app.route('/')
def index():
    """Главная страница"""
    # Обновляем статистику
    stats = get_statistics_internal()
    return render_template('index.html', 
                         model_available=model_available,
                         model_status=model_status,
                         stats=stats)

@app.route('/upload', methods=['POST'])
def upload_file():
    """Загрузка файла (только изображения)"""
    if 'file' not in request.files:
        return jsonify({'success': False, 'error': 'Файл не найден'})
    
    file = request.files['file']
    
    if file.filename == '':
        return jsonify({'success': False, 'error': 'Файл не выбран'})
    
    # Проверяем формат файла (только изображения)
    if not allowed_file(file.filename):
        return jsonify({
            'success': False, 
            'error': 'Неподдерживаемый формат файла. Разрешены только: ' + 
                    ', '.join(Config.ALLOWED_IMAGE_EXTENSIONS)
        })
    
    if not detector:
        return jsonify({
            'success': False, 
            'error': 'Модель не загружена. Скачайте yolo11n.pt'
        })
    
    # Сохраняем файл
    request_id = str(uuid.uuid4())
    filename = f"{request_id}_{secure_filename(file.filename)}"
    file_path = Config.UPLOAD_FOLDER / filename
    file.save(file_path)
    
    # Сохраняем информацию о запросе
    requests_db[request_id] = {
        'request_id': request_id,
        'filename': file.filename,
        'file_type': 'image',
        'status': 'processing',
        'upload_time': datetime.now().isoformat(),
        'unique_elephants_count': 0,
        'processing_time': 0,
        'output_path': '',
        'file_size': os.path.getsize(file_path)
    }
    
    save_database(requests_db)
    
    # Запускаем обработку в фоне
    thread = threading.Thread(target=process_image_task, args=(request_id, str(file_path)))
    thread.daemon = True
    thread.start()
    
    return jsonify({
        'success': True,
        'request_id': request_id,
        'message': 'Изображение загружено и начата обработка',
        'filename': file.filename
    })

@app.route('/status/<request_id>')
def get_status(request_id):
    """Получение статуса обработки"""
    if request_id not in requests_db:
        return jsonify({'success': False, 'error': 'Запрос не найден'})
    
    request_data = requests_db[request_id]
    
    return jsonify({
        'success': True,
        'request_id': request_data['request_id'],
        'filename': request_data['filename'],
        'file_type': request_data['file_type'],
        'status': request_data.get('status', 'unknown'),
        'upload_time': request_data['upload_time'],
        'unique_elephants_count': request_data.get('unique_elephants_count', 0),
        'processing_time': request_data.get('processing_time', 0),
        'file_size': request_data.get('file_size', 0)
    })

@app.route('/result/<request_id>')
def get_result(request_id):
    """Получение результата"""
    if request_id not in requests_db:
        return jsonify({'success': False, 'error': 'Запрос не найден'})
    
    request_data = requests_db[request_id]
    
    if request_data.get('status') != 'completed':
        return jsonify({'success': False, 'error': 'Обработка не завершена'})
    
    output_path = request_data.get('output_path')
    
    if not output_path or not Path(output_path).exists():
        return jsonify({'success': False, 'error': 'Результат не найден'})
    
    return send_file(
        output_path,
        mimetype='image/jpeg',
        as_attachment=True,
        download_name=f"result_{request_id}.jpg"
    )

@app.route('/result_preview/<request_id>')
def get_result_preview(request_id):
    """Получение превью результата (для отображения в браузере)"""
    if request_id not in requests_db:
        return jsonify({'success': False, 'error': 'Запрос не найден'})
    
    request_data = requests_db[request_id]
    
    if request_data.get('status') != 'completed':
        return jsonify({'success': False, 'error': 'Обработка не завершена'})
    
    output_path = request_data.get('output_path')
    
    if not output_path or not Path(output_path).exists():
        return jsonify({'success': False, 'error': 'Результат не найден'})
    
    return send_file(output_path)

@app.route('/report/<request_id>/<format>')
def generate_report(request_id, format):
    """Генерация отчета"""
    if request_id not in requests_db:
        return jsonify({'success': False, 'error': 'Запрос не найден'})
    
    request_data = requests_db[request_id]
    
    if request_data.get('status') != 'completed':
        return jsonify({'success': False, 'error': 'Отчет можно сгенерировать только для завершенных запросов'})
    
    # Генерируем отчет
    try:
        from report_generator import ReportGenerator
        report_generator = ReportGenerator()
        
        statistics = request_data.get('statistics', {})
        
        if format.lower() == 'pdf':
            report_path = report_generator.generate_pdf_report(request_data, statistics)
            mimetype = 'application/pdf'
            download_name = f"report_{request_id}.pdf"
        elif format.lower() in ['excel', 'xlsx']:
            report_path = report_generator.generate_excel_report(request_data, statistics)
            mimetype = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            download_name = f"report_{request_id}.xlsx"
        else:
            return jsonify({'success': False, 'error': 'Неподдерживаемый формат отчета'})
        
        return send_file(
            report_path,
            mimetype=mimetype,
            as_attachment=True,
            download_name=download_name
        )
    except Exception as e:
        return jsonify({'success': False, 'error': f'Ошибка генерации отчета: {e}'})

@app.route('/history')
def get_history():
    """Получение истории запросов"""
    # Получаем параметры
    limit = request.args.get('limit', 50, type=int)
    offset = request.args.get('offset', 0, type=int)
    
    # Сортируем по времени (новые сначала)
    sorted_requests = sorted(
        list(requests_db.values()), 
        key=lambda x: x.get('upload_time', ''), 
        reverse=True
    )
    
    # Применяем пагинацию
    paginated_requests = sorted_requests[offset:offset + limit]
    
    return jsonify({
        'success': True,
        'requests': paginated_requests,
        'total': len(requests_db),
        'offset': offset,
        'limit': limit
    })

@app.route('/delete_request/<request_id>', methods=['DELETE'])
def delete_request(request_id):
    """Удаление одного запроса"""
    if request_id not in requests_db:
        return jsonify({'success': False, 'error': 'Запрос не найден'})
    
    # Удаляем файлы если они есть
    request_data = requests_db[request_id]
    
    # Удаляем загруженный файл
    uploaded_file = Config.UPLOAD_FOLDER / f"{request_id}_{secure_filename(request_data['filename'])}"
    if uploaded_file.exists():
        try:
            uploaded_file.unlink()
        except:
            pass
    
    # Удаляем результат если есть
    output_path = request_data.get('output_path')
    if output_path and Path(output_path).exists():
        try:
            Path(output_path).unlink()
        except:
            pass
    
    # Удаляем из базы данных
    del requests_db[request_id]
    save_database(requests_db)
    
    return jsonify({
        'success': True,
        'message': f'Запрос {request_id} удален'
    })

@app.route('/clear_history', methods=['DELETE'])
def clear_history():
    """Очистка всей истории"""
    try:
        # Удаляем все файлы
        for request_id, request_data in list(requests_db.items()):
            # Удаляем загруженный файл
            uploaded_file = Config.UPLOAD_FOLDER / f"{request_id}_{secure_filename(request_data['filename'])}"
            if uploaded_file.exists():
                try:
                    uploaded_file.unlink()
                except:
                    pass
            
            # Удаляем результат если есть
            output_path = request_data.get('output_path')
            if output_path and Path(output_path).exists():
                try:
                    Path(output_path).unlink()
                except:
                    pass
        
        # Очищаем базу данных
        requests_db.clear()
        save_database(requests_db)
        
        return jsonify({
            'success': True,
            'message': 'Вся история удалена'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Ошибка при очистке истории: {e}'
        })

@app.route('/reset_statistics', methods=['DELETE'])
def reset_statistics():
    """Сброс статистики (очистка всей истории)"""
    return clear_history()

def get_statistics_internal():
    """Внутренняя функция для получения статистики"""
    total_requests = len(requests_db)
    completed_requests = len([r for r in requests_db.values() if r.get('status') == 'completed'])
    failed_requests = len([r for r in requests_db.values() if r.get('status') == 'failed'])
    processing_requests = len([r for r in requests_db.values() if r.get('status') == 'processing'])
    
    total_elephants = sum([r.get('unique_elephants_count', 0) for r in requests_db.values()])
    
    total_processing_time = sum([r.get('processing_time', 0) for r in requests_db.values()])
    avg_time = total_processing_time / completed_requests if completed_requests > 0 else 0
    
    stats = {
        'total_requests': total_requests,
        'completed_requests': completed_requests,
        'failed_requests': failed_requests,
        'processing_requests': processing_requests,
        'total_elephants_detected': total_elephants,
        'avg_processing_time': avg_time,
        'total_processing_time': total_processing_time
    }
    
    return stats

@app.route('/statistics')
def get_statistics():
    """Получение общей статистики"""
    stats = get_statistics_internal()
    return jsonify(stats)

@app.route('/check_model')
def check_model_status():
    """Проверка статуса модели"""
    return jsonify({
        'success': True,
        'model_available': model_available,
        'model_status': model_status,
        'model_path': str(Config.MODEL_PATH),
        'model_exists': Config.MODEL_PATH.exists()
    })

@app.route('/download_model_auto')
def download_model_auto():
    """Пытается скачать модель автоматически"""
    try:
        from ultralytics import YOLO
        model = YOLO('yolo11n.pt')
        return jsonify({
            'success': True, 
            'message': 'Модель скачана. Перезагрузите страницу.'
        })
    except Exception as e:
        return jsonify({
            'success': False, 
            'error': str(e),
            'message': 'Скачайте модель вручную по ссылке выше'
        })

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    """Отдача загруженных файлов"""
    return send_from_directory(Config.UPLOAD_FOLDER, filename)

@app.route('/outputs/<filename>')
def output_file(filename):
    """Отдача обработанных файлов"""
    return send_from_directory(Config.OUTPUT_FOLDER, filename)

if __name__ == '__main__':
    print("="*60)
    print("Детектор слонов - Веб-интерфейс")
    print("="*60)
    print(f"Модель: {model_status}")
    print(f"Детектор: {'Инициализирован' if detector else 'Не инициализирован'}")
    print(f"Поддержка: Только изображения")
    print(f"Разрешенные форматы: {', '.join(Config.ALLOWED_IMAGE_EXTENSIONS)}")
    print(f"Загруженные файлы: {Config.UPLOAD_FOLDER}")
    print(f"Результаты: {Config.OUTPUT_FOLDER}")
    print(f"Записей в базе: {len(requests_db)}")
    print("="*60)
    print("Сервер запущен: http://127.0.0.1:5000")
    print("="*60)
    
    app.run(debug=True, host='0.0.0.0', port=5000)