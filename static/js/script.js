/**
 * Основной JavaScript для веб-интерфейса детектора слонов
 * Только для обработки изображений
 */

document.addEventListener('DOMContentLoaded', function() {
    // Элементы интерфейса
    const fileInput = document.getElementById('fileInput');
    const fileUploadArea = document.getElementById('fileUploadArea');
    const fileName = document.getElementById('fileName');
    const clearFileBtn = document.getElementById('clearFileBtn');
    const uploadForm = document.getElementById('uploadForm');
    const uploadBtn = document.getElementById('uploadBtn');
    
    const statusSection = document.getElementById('statusSection');
    const statusText = document.getElementById('statusText');
    const progressBar = document.getElementById('progressBar');
    const requestIdElement = document.getElementById('requestId');
    const currentFile = document.getElementById('currentFile');
    const currentStatus = document.getElementById('currentStatus');
    const currentElephants = document.getElementById('currentElephants');
    const currentTime = document.getElementById('currentTime');
    
    const resultSection = document.getElementById('resultSection');
    const noResult = document.getElementById('noResult');
    const elephantCount = document.getElementById('elephantCount');
    const resultTitle = document.getElementById('resultTitle');
    const resultPreview = document.getElementById('resultPreview');
    const resultDetails = document.getElementById('resultDetails');
    const downloadResultBtn = document.getElementById('downloadResultBtn');
    const generateReportBtn = document.getElementById('generateReportBtn');
    const generateExcelBtn = document.getElementById('generateExcelBtn');
    
    const refreshHistoryBtn = document.getElementById('refreshHistoryBtn');
    const clearHistoryBtn = document.getElementById('clearHistoryBtn');
    const resetStatsBtn = document.getElementById('resetStatsBtn');
    const historyList = document.getElementById('historyList');
    
    const messageModal = document.getElementById('messageModal');
    const modalTitle = document.getElementById('modalTitle');
    const modalMessage = document.getElementById('modalMessage');
    const modalOkBtn = document.getElementById('modalOkBtn');
    const closeModal = document.querySelector('.close-modal');
    
    const confirmModal = document.getElementById('confirmModal');
    const confirmTitle = document.getElementById('confirmTitle');
    const confirmMessage = document.getElementById('confirmMessage');
    const confirmCancelBtn = document.getElementById('confirmCancelBtn');
    const confirmOkBtn = document.getElementById('confirmOkBtn');
    const closeConfirmModal = document.querySelector('.close-confirm-modal');
    
    // Текущий активный запрос
    let currentRequestId = null;
    let statusCheckInterval = null;
    
    // Инициализация
    init();
    
    // ========== ФУНКЦИИ ИНИЦИАЛИЗАЦИИ ==========
    
    function init() {
        // Загрузка истории при старте
        loadHistory();
        
        // Установка обработчиков событий
        setupEventListeners();
    }
    
    function setupEventListeners() {
        // Выбор файла
        fileInput.addEventListener('change', handleFileSelect);
        
        // Drag and drop
        setupDragAndDrop();
        
        // Очистка выбранного файла
        clearFileBtn.addEventListener('click', clearSelectedFile);
        
        // Загрузка файла
        uploadForm.addEventListener('submit', handleFileUpload);
        
        // История
        refreshHistoryBtn.addEventListener('click', () => {
            loadHistory();
            showNotification('История обновлена', 'info');
        });
        
        clearHistoryBtn.addEventListener('click', () => {
            showConfirmModal(
                'Очистить историю',
                'Вы уверены, что хотите удалить всю историю запросов? Это действие нельзя отменить.',
                clearAllHistory
            );
        });
        
        resetStatsBtn.addEventListener('click', () => {
            showConfirmModal(
                'Сбросить статистику',
                'Вы уверены, что хотите сбросить всю статистику? Это удалит все данные о запросах.',
                resetStatistics
            );
        });
        
        // Модальные окна
        modalOkBtn.addEventListener('click', hideMessageModal);
        closeModal.addEventListener('click', hideMessageModal);
        window.addEventListener('click', (e) => {
            if (e.target === messageModal) hideMessageModal();
        });
        
        confirmCancelBtn.addEventListener('click', hideConfirmModal);
        closeConfirmModal.addEventListener('click', hideConfirmModal);
        window.addEventListener('click', (e) => {
            if (e.target === confirmModal) hideConfirmModal();
        });
    }
    
    function setupDragAndDrop() {
        // Предотвращаем стандартное поведение браузера
        ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
            fileUploadArea.addEventListener(eventName, preventDefaults, false);
            document.body.addEventListener(eventName, preventDefaults, false);
        });
        
        // Подсвечиваем область при перетаскивании
        ['dragenter', 'dragover'].forEach(eventName => {
            fileUploadArea.addEventListener(eventName, highlight, false);
        });
        
        ['dragleave', 'drop'].forEach(eventName => {
            fileUploadArea.addEventListener(eventName, unhighlight, false);
        });
        
        // Обработка сброса файла
        fileUploadArea.addEventListener('drop', handleDrop, false);
        
        function preventDefaults(e) {
            e.preventDefault();
            e.stopPropagation();
        }
        
        function highlight() {
            fileUploadArea.classList.add('drag-over');
        }
        
        function unhighlight() {
            fileUploadArea.classList.remove('drag-over');
        }
        
        function handleDrop(e) {
            const dt = e.dataTransfer;
            const files = dt.files;
            
            if (files.length > 0) {
                fileInput.files = files;
                handleFileSelect({ target: { files: files } });
            }
        }
    }
    
    // ========== ОБРАБОТКА ФАЙЛОВ ==========
    
    function handleFileSelect(e) {
        const file = e.target.files[0];
        if (file) {
            // Проверка размера файла (макс 100MB для изображений)
            if (file.size > 100 * 1024 * 1024) {
                showError('Файл слишком большой. Максимальный размер: 100MB');
                clearSelectedFile();
                return;
            }
            
            // Проверка формата - ТОЛЬКО ИЗОБРАЖЕНИЯ
            const validImageTypes = ['image/jpeg', 'image/png', 'image/gif', 'image/bmp'];
            
            if (!validImageTypes.includes(file.type)) {
                showError('Неподдерживаемый формат файла. Используйте JPG, PNG, GIF или BMP');
                clearSelectedFile();
                return;
            }
            
            fileName.querySelector('span').textContent = file.name;
            fileName.classList.add('has-file');
            clearFileBtn.style.display = 'block';
            
            // Включаем кнопку загрузки если модель доступна
            if (uploadBtn.disabled) {
                uploadBtn.disabled = false;
            }
        }
    }
    
    function clearSelectedFile() {
        fileInput.value = '';
        fileName.querySelector('span').textContent = 'Файл не выбран';
        fileName.classList.remove('has-file');
        clearFileBtn.style.display = 'none';
    }
    
    async function handleFileUpload(e) {
        e.preventDefault();
        
        const file = fileInput.files[0];
        if (!file) {
            showError('Пожалуйста, выберите файл');
            return;
        }
        
        // Блокируем кнопку
        uploadBtn.disabled = true;
        uploadBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Загрузка...';
        
        try {
            const formData = new FormData();
            formData.append('file', file);
            
            const response = await fetch('/upload', {
                method: 'POST',
                body: formData
            });
            
            const data = await response.json();
            
            if (response.ok && data.success) {
                currentRequestId = data.request_id;
                
                // Показываем статус обработки
                showStatusSection();
                updateStatus('Начата обработка файла...', 10);
                
                // Обновляем информацию о запросе
                updateRequestInfo(data.request_id, data.filename);
                
                // Запускаем проверку статуса
                startStatusCheck(data.request_id);
                
                // Обновляем историю
                loadHistory();
                
                showNotification('Файл загружен успешно', 'success');
                
            } else {
                showError(data.error || 'Ошибка при загрузке файла');
                uploadBtn.disabled = false;
                uploadBtn.innerHTML = '<i class="fas fa-play"></i> Начать обработку';
            }
            
        } catch (error) {
            console.error('Ошибка:', error);
            showError('Ошибка соединения с сервером');
            uploadBtn.disabled = false;
            uploadBtn.innerHTML = '<i class="fas fa-play"></i> Начать обработку';
        }
    }
    
    // ========== СТАТУС ОБРАБОТКИ ==========
    
    function showStatusSection() {
        statusSection.style.display = 'block';
        statusSection.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
    
    function updateRequestInfo(requestId, filename) {
        requestIdElement.textContent = requestId;
        currentFile.textContent = filename;
        currentStatus.textContent = 'processing';
        currentStatus.className = 'info-value status-processing';
        currentElephants.textContent = '0';
        currentTime.textContent = '0 сек';
    }
    
    function startStatusCheck(requestId) {
        // Останавливаем предыдущий интервал
        if (statusCheckInterval) {
            clearInterval(statusCheckInterval);
        }
        
        // Запускаем новый интервал
        statusCheckInterval = setInterval(() => {
            checkRequestStatus(requestId);
        }, 2000);
    }
    
    async function checkRequestStatus(requestId) {
        try {
            const response = await fetch(`/status/${requestId}`);
            const data = await response.json();
            
            if (response.ok && data.success) {
                // Обновляем информацию о статусе
                currentStatus.textContent = data.status;
                currentStatus.className = `info-value status-${data.status}`;
                currentElephants.textContent = data.unique_elephants_count;
                currentTime.textContent = `${data.processing_time.toFixed(1)} сек`;
                
                // Обновляем прогресс
                let progress = 10;
                if (data.status === 'processing') {
                    progress = 50;
                    updateStatus('Обработка файла...', progress);
                } else if (data.status === 'completed') {
                    progress = 100;
                    updateStatus('Обработка завершена!', progress);
                    
                    // Останавливаем проверку
                    clearInterval(statusCheckInterval);
                    
                    // Показываем результат
                    setTimeout(() => {
                        showResult(data);
                    }, 500);
                    
                    // Обновляем историю
                    loadHistory();
                    
                    showNotification('Обработка завершена успешно', 'success');
                    
                } else if (data.status === 'failed') {
                    updateStatus('Ошибка обработки', 0);
                    clearInterval(statusCheckInterval);
                    showError('Ошибка при обработке файла');
                }
                
            } else {
                showError(data.error || 'Ошибка при проверке статуса');
            }
            
        } catch (error) {
            console.error('Ошибка проверки статуса:', error);
        }
    }
    
    function updateStatus(text, progress) {
        statusText.textContent = text;
        progressBar.style.width = `${progress}%`;
    }
    
    // ========== ПОКАЗ РЕЗУЛЬТАТОВ ==========
    
    async function showResult(data) {
        // Показываем секцию с результатами
        resultSection.style.display = 'block';
        noResult.style.display = 'none';
        
        // Обновляем счетчик слонов
        elephantCount.textContent = data.unique_elephants_count || 0;
        
        // Загружаем детали результата
        await loadResultDetails(data.request_id);
        
        // Загружаем превью (только изображение)
        await loadResultPreview(data.request_id);
        
        // Обновляем кнопки действий
        updateActionButtons(data.request_id);
        
        // Разблокируем кнопку загрузки
        uploadBtn.disabled = false;
        uploadBtn.innerHTML = '<i class="fas fa-play"></i> Начать обработку';
        
        // Прокручиваем к результатам
        resultSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
    
    async function loadResultPreview(requestId) {
        try {
            const response = await fetch(`/result_preview/${requestId}`);
            
            if (response.ok) {
                const blob = await response.blob();
                const url = URL.createObjectURL(blob);
                
                resultPreview.innerHTML = `
                    <img src="${url}" alt="Результат детекции" 
                         style="width: 100%; height: auto; max-height: 400px; object-fit: contain; border-radius: 8px;">
                `;
            } else {
                resultPreview.innerHTML = `
                    <div class="preview-placeholder">
                        <i class="fas fa-exclamation-triangle" style="color: #e74c3c;"></i>
                        <p>Не удалось загрузить превью</p>
                    </div>
                `;
            }
        } catch (error) {
            console.error('Ошибка загрузки превью:', error);
            resultPreview.innerHTML = `
                <div class="preview-placeholder">
                    <i class="fas fa-exclamation-triangle" style="color: #e74c3c;"></i>
                    <p>Ошибка загрузки превью</p>
                </div>
            `;
        }
    }
    
    async function loadResultDetails(requestId) {
        resultDetails.innerHTML = `
            <div class="details-loading">
                <i class="fas fa-spinner fa-spin"></i> Загрузка деталей...
            </div>
        `;
        
        try {
            const response = await fetch(`/status/${requestId}`);
            const data = await response.json();
            
            if (response.ok && data.success) {
                let detailsHTML = `
                    <div class="details-item">
                        <span class="details-label">Файл:</span>
                        <span class="details-value">${data.filename}</span>
                    </div>
                    <div class="details-item">
                        <span class="details-label">Размер файла:</span>
                        <span class="details-value">${formatFileSize(data.file_size)}</span>
                    </div>
                    <div class="details-item">
                        <span class="details-label">Время обработки:</span>
                        <span class="details-value">${data.processing_time ? data.processing_time.toFixed(2) : 0} сек</span>
                    </div>
                    <div class="details-item">
                        <span class="details-label">Статус:</span>
                        <span class="details-value status-${data.status}">${data.status === 'completed' ? 'Завершено' : 'Ошибка'}</span>
                    </div>
                `;
                
                resultDetails.innerHTML = detailsHTML;
                
            } else {
                resultDetails.innerHTML = '<div class="error">Не удалось загрузить детали</div>';
            }
            
        } catch (error) {
            console.error('Ошибка загрузки деталей:', error);
            resultDetails.innerHTML = '<div class="error">Ошибка загрузки деталей</div>';
        }
    }
    
    function updateActionButtons(requestId) {
        downloadResultBtn.onclick = () => downloadResult(requestId);
        generateReportBtn.onclick = () => generateReport('pdf', requestId);
        generateExcelBtn.onclick = () => generateReport('excel', requestId);
    }
    
    function downloadResult(requestId = currentRequestId) {
        if (!requestId) {
            showError('Нет активного запроса для скачивания');
            return;
        }
        
        window.open(`/result/${requestId}`, '_blank');
    }
    
    function generateReport(format, requestId = currentRequestId) {
        if (!requestId) {
            showError('Нет активного запроса для генерации отчета');
            return;
        }
        
        window.open(`/report/${requestId}/${format}`, '_blank');
    }
    
    // ========== ИСТОРИЯ ЗАПРОСОВ ==========
    
    async function loadHistory() {
        historyList.innerHTML = `
            <div class="history-loading">
                <i class="fas fa-spinner fa-spin"></i> Загрузка истории...
            </div>
        `;
        
        try {
            const response = await fetch('/history?limit=10&offset=0');
            const data = await response.json();
            
            if (response.ok && data.success) {
                updateHistoryDisplay(data.requests, data.total);
            } else {
                historyList.innerHTML = '<div class="history-empty">Ошибка загрузки истории</div>';
            }
            
        } catch (error) {
            console.error('Ошибка загрузки истории:', error);
            historyList.innerHTML = '<div class="history-empty">Ошибка загрузки истории</div>';
        }
    }
    
    function updateHistoryDisplay(requests, total) {
        if (requests.length === 0) {
            historyList.innerHTML = `
                <div class="history-empty">
                    <i class="fas fa-history"></i>
                    <p>История запросов пуста</p>
                </div>
            `;
            return;
        }
        
        let historyHTML = '';
        
        requests.forEach(request => {
            const date = new Date(request.upload_time);
            const formattedDate = date.toLocaleDateString('ru-RU', {
                day: '2-digit',
                month: '2-digit',
                hour: '2-digit',
                minute: '2-digit'
            });
            
            // Используем иконку для изображения (видео больше нет)
            historyHTML += `
                <div class="history-item">
                    <div class="history-filename" title="${request.filename}">
                        <i class="fas fa-image" style="margin-right: 8px; color: var(--gray-500);"></i>
                        ${request.filename}
                    </div>
                    <div class="history-status status-${request.status}">
                        ${request.status === 'completed' ? 'Завершено' : 
                          request.status === 'processing' ? 'Обработка' : 
                          request.status === 'failed' ? 'Ошибка' : request.status}
                    </div>
                    <div class="history-elephants">
                        ${request.unique_elephants_count || 0}
                    </div>
                    <div class="history-actions">
                        <button class="history-action-btn view" onclick="viewRequest('${request.request_id}')" 
                                title="Просмотреть" ${request.status !== 'completed' ? 'disabled' : ''}>
                            <i class="fas fa-eye"></i>
                        </button>
                        <button class="history-action-btn delete" onclick="deleteRequest('${request.request_id}')" 
                                title="Удалить">
                            <i class="fas fa-trash"></i>
                        </button>
                    </div>
                </div>
            `;
        });
        
        historyList.innerHTML = historyHTML;
    }
    
    async function deleteRequest(requestId) {
        showConfirmModal(
            'Удалить запрос',
            'Вы уверены, что хотите удалить этот запрос? Это действие нельзя отменить.',
            async () => {
                try {
                    const response = await fetch(`/delete_request/${requestId}`, {
                        method: 'DELETE'
                    });
                    
                    const data = await response.json();
                    
                    if (response.ok && data.success) {
                        showNotification(data.message, 'success');
                        
                        // Если удалили текущий запрос, скрываем результат
                        if (requestId === currentRequestId) {
                            resultSection.style.display = 'none';
                            noResult.style.display = 'block';
                            currentRequestId = null;
                        }
                        
                        // Обновляем историю
                        loadHistory();
                        
                    } else {
                        showError(data.error || 'Ошибка при удалении запроса');
                    }
                    
                } catch (error) {
                    showError('Ошибка соединения с сервером');
                }
            }
        );
    }
    
    async function clearAllHistory() {
        try {
            const response = await fetch('/clear_history', {
                method: 'DELETE'
            });
            
            const data = await response.json();
            
            if (response.ok && data.success) {
                showNotification(data.message, 'success');
                
                // Скрываем текущий результат
                resultSection.style.display = 'none';
                noResult.style.display = 'block';
                currentRequestId = null;
                
                // Скрываем статус
                statusSection.style.display = 'none';
                
                // Обновляем историю
                loadHistory();
                
            } else {
                showError(data.error || 'Ошибка при очистке истории');
            }
            
        } catch (error) {
            showError('Ошибка соединения с сервером');
        }
    }
    
    async function resetStatistics() {
        try {
            const response = await fetch('/reset_statistics', {
                method: 'DELETE'
            });
            
            const data = await response.json();
            
            if (response.ok && data.success) {
                showNotification('Статистика сброшена', 'success');
                
            } else {
                showError(data.error || 'Ошибка при сбросе статистики');
            }
            
        } catch (error) {
            showError('Ошибка соединения с сервером');
        }
    }
    
    function viewRequest(requestId) {
        // Загружаем информацию о запросе
        checkRequestStatus(requestId);
        
        // Прокручиваем к результатам
        resultSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
    
    // ========== УТИЛИТЫ ИНТЕРФЕЙСА ==========
    
    function formatFileSize(bytes) {
        if (bytes === 0) return '0 Bytes';
        
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }
    
    function showMessage(title, message) {
        modalTitle.textContent = title;
        modalMessage.textContent = message;
        messageModal.style.display = 'block';
    }
    
    function hideMessageModal() {
        messageModal.style.display = 'none';
    }
    
    function showConfirmModal(title, message, callback) {
        confirmTitle.textContent = title;
        confirmMessage.textContent = message;
        confirmModal.style.display = 'block';
        
        // Сохраняем callback
        confirmOkBtn.onclick = () => {
            hideConfirmModal();
            if (callback) callback();
        };
    }
    
    function hideConfirmModal() {
        confirmModal.style.display = 'none';
    }
    
    function showError(message) {
        showMessage('Ошибка', message);
    }
    
    function showNotification(message, type = 'info') {
        // Удаляем старые уведомления
        const oldNotifications = document.querySelectorAll('.notification');
        oldNotifications.forEach(notification => notification.remove());
        
        // Создаем новое уведомление
        const notification = document.createElement('div');
        notification.className = `notification ${type}`;
        
        const icon = type === 'success' ? 'fa-check-circle' :
                     type === 'error' ? 'fa-exclamation-circle' :
                     'fa-info-circle';
        
        notification.innerHTML = `
            <i class="fas ${icon}"></i>
            <span>${message}</span>
        `;
        
        document.body.appendChild(notification);
        
        // Удаляем уведомление через 5 секунд
        setTimeout(() => {
            if (notification.parentNode) {
                notification.parentNode.removeChild(notification);
            }
        }, 5000);
    }
    
    // Экспортируем функции для использования в HTML
    window.viewRequest = viewRequest;
    window.deleteRequest = deleteRequest;
});