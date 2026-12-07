import os
import json
import uuid
import hashlib
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash

app = Flask(__name__)
app.secret_key = 'super_secret_key_for_flash_messages'

# Базовые директории
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, 'upload')
DB_FILE = os.path.join(BASE_DIR, 'files.json')

# Запрещенные расширения
FORBIDDEN_EXTENSIONS = {'.exe', '.sh', '.php', '.js'}

# Создаем папку для загрузок, если её нет
os.makedirs(UPLOAD_DIR, exist_ok=True)


def load_db():
    """Загружает информацию о файлах из JSON"""
    if not os.path.exists(DB_FILE):
        return []
    with open(DB_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_db(data):
    """Сохраняет информацию о файлах в JSON"""
    with open(DB_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)


def get_md5(file_stream):
    """Вычисляет MD5-хэш файла и возвращает указатель в начало"""
    hash_md5 = hashlib.md5()
    for chunk in iter(lambda: file_stream.read(4096), b""):
        hash_md5.update(chunk)
    file_stream.seek(0)  # Возвращаем курсор в начало для дальнейшего сохранения
    return hash_md5.hexdigest()


@app.route('/')
def index():
    """Главная страница со списком файлов"""
    files = load_db()
    return render_template('index.html', files=files)


@app.route('/upload', methods=['POST'])
def upload_file():
    """Обработка загрузки файла"""
    if 'file' not in request.files:
        flash('Файл не выбран', 'error')
        return redirect(url_for('index'))

    file = request.files['file']
    if file.filename == '':
        flash('Файл не выбран', 'error')
        return redirect(url_for('index'))

    # Получаем оригинальное имя и расширение
    original_name = file.filename
    ext = os.path.splitext(original_name)[1].lower()

    # 1. Проверка запрещенных расширений
    if ext in FORBIDDEN_EXTENSIONS:
        flash(f'Загрузка файлов с расширением {ext} запрещена!', 'error')
        return redirect(url_for('index'))

    # 2. Проверка на дубликат (MD5)
    file_hash = get_md5(file.stream)
    files_db = load_db()
    
    for item in files_db:
        if item['md5'] == file_hash:
            flash(f'Этот файл уже был загружен ранее (Дубликат: {item["original_name"]})', 'error')
            return redirect(url_for('index'))

    # 3. Генерация UUID имени
    file_uuid = uuid.uuid4().hex
    new_filename = file_uuid + ext

    # Формируем пути (например: upload/99/6d/uuid.jpg)
    part1 = file_uuid[:2]
    part2 = file_uuid[2:4]
    
    # Директории на диске
    target_dir = os.path.join(UPLOAD_DIR, part1, part2)
    os.makedirs(target_dir, exist_ok=True)
    
    # Полный путь для сохранения
    save_path = os.path.join(target_dir, new_filename)
    file.save(save_path)

    # Относительный путь для отображения в веб-интерфейсе
    web_path = f"/upload/{part1}/{part2}/{new_filename}"

    # 4. Сохранение метаданных в БД
    new_record = {
        "uuid_name": new_filename,
        "original_name": original_name,
        "path": web_path,
        "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "ext": ext,
        "md5": file_hash
    }
    
    files_db.append(new_record)
    save_db(files_db)

    flash('Файл успешно загружен!', 'success')
    return redirect(url_for('index'))


# Маршрут для доступа к загруженным файлам
@app.route('/upload/<path:filename>')
def uploaded_file(filename):
    from flask import send_from_directory
    return send_from_directory(UPLOAD_DIR, filename)


if __name__ == '__main__':
    app.run(debug=True)