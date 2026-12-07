from flask import Flask, request, jsonify
from datetime import datetime, timezone, timedelta
import re

app = Flask(__name__)

tasks = []
next_id = 1

def now_iso():
    return datetime.now(timezone.utc).isoformat()

def normalize(title):
    if not isinstance(title, str):
        return ""
    return re.sub(r'\s+', ' ', title).strip().lower()

def err(message, code):
    return jsonify({"error": message}), code

def find_task(task_id):
    for t in tasks:
        if t["id"] == task_id:
            return t
    return None

def title_exists(title, exclude_id=None):
    norm = normalize(title)
    for t in tasks:
        if t["id"] != exclude_id and normalize(t["title"]) == norm:
            return True
    return False

def validate_title(data, exclude_id=None):
    if "title" not in data:
        return None, err("Поле 'title' обязательно", 400)
    
    title = data["title"]
    if not isinstance(title, str):
        return None, err("Поле 'title' должно быть строкой", 422)
    
    title = title.strip()
    if not title:
        return None, err("Поле 'title' не может быть пустым", 422)
    if len(title) > 200:
        return None, err("Поле 'title' не может быть длиннее 200 символов", 422)
    
    if title_exists(title, exclude_id):
        return None, err("Задача с таким названием уже существует", 409)
        
    return title, None

def seed():
    global tasks, next_id
    tasks.clear()
    now = datetime.now(timezone.utc)
    
    seed_data = [
        ("Купить молоко", True, 5),
        ("Выучить REST", False, 4),
        ("Сдать лабораторную", True, 3),
        ("Проверить почту", False, 2),
        ("Позвонить маме", False, 1)
    ]
    
    for i, (title, done, hours_ago) in enumerate(seed_data, start=1):
        created_at = (now - timedelta(hours=hours_ago)).isoformat()
        tasks.append({
            "id": i,
            "title": title,
            "done": done,
            "created_at": created_at
        })
    
    next_id = len(tasks) + 1

seed()

@app.route("/", methods=["GET"])
def index():
    return jsonify({
        "service": "tasks-api",
        "seed": len(tasks),
        "endpoints": [
            "GET /",
            "GET /tasks",
            "GET /tasks/<id>",
            "POST /tasks",
            "PUT /tasks/<id>",
            "PATCH /tasks/<id>",
            "DELETE /tasks/<id>"
        ]
    }), 200

@app.route("/tasks", methods=["GET"])
def get_tasks():
    # 1. Parse query params
    done_param = request.args.get("done")
    q_param = request.args.get("q")
    sort_param = request.args.get("sort", "created_at")
    order_param = request.args.get("order", "asc")
    page_param = request.args.get("page", "1")
    per_page_param = request.args.get("per_page", "10")

    # Validation
    done_filter = None
    if done_param is not None:
        if done_param.lower() == "true":
            done_filter = True
        elif done_param.lower() == "false":
            done_filter = False
        else:
            return err("Параметр 'done' должен быть 'true' или 'false'", 400)

    if sort_param not in ("id", "title", "created_at"):
        return err("Параметр 'sort' должен быть 'id', 'title' или 'created_at'", 400)

    if order_param not in ("asc", "desc"):
        return err("Параметр 'order' должен быть 'asc' или 'desc'", 400)

    try:
        page = int(page_param)
        if page < 1:
            raise ValueError
    except ValueError:
        return err("Параметр 'page' должен быть целым числом >= 1", 400)

    try:
        per_page = int(per_page_param)
        if not (1 <= per_page <= 100):
            raise ValueError
    except ValueError:
        return err("Параметр 'per_page' должен быть целым числом от 1 до 100", 400)

    # 2. Filtering
    filtered = tasks[:]
    
    if done_filter is not None:
        filtered = [t for t in filtered if t["done"] == done_filter]
        
    if q_param:
        norm_q = normalize(q_param)
        filtered = [t for t in filtered if norm_q in normalize(t["title"])]

    # 3. Sorting
    reverse = (order_param == "desc")
    # Need stable sort. For title, case-insensitive? Usually yes.
    if sort_param == "id":
        filtered.sort(key=lambda x: x["id"], reverse=reverse)
    elif sort_param == "title":
        filtered.sort(key=lambda x: normalize(x["title"]), reverse=reverse)
    elif sort_param == "created_at":
        filtered.sort(key=lambda x: x["created_at"], reverse=reverse)

    # 4. Pagination
    total = len(filtered)
    pages = max(1, (total + per_page - 1) // per_page)
    
    start_idx = (page - 1) * per_page
    end_idx = start_idx + per_page
    items = filtered[start_idx:end_idx]

    return jsonify({
        "items": items,
        "page": page,
        "per_page": per_page,
        "total": total,
        "pages": pages
    }), 200

@app.route("/tasks/<int:task_id>", methods=["GET"])
def get_task(task_id):
    task = find_task(task_id)
    if not task:
        return err("задача не найдена", 404)
    return jsonify(task), 200

@app.route("/tasks", methods=["POST"])
def create_task():
    global next_id
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return err("Тело запроса должно быть JSON-объектом", 400)

    title, error = validate_title(data)
    if error:
        return error

    done = bool(data.get("done", False))

    new_task = {
        "id": next_id,
        "title": title,
        "done": done,
        "created_at": now_iso()
    }
    tasks.append(new_task)
    next_id += 1

    return jsonify(new_task), 201

@app.route("/tasks/<int:task_id>", methods=["PUT"])
def update_task_put(task_id):
    task = find_task(task_id)
    if not task:
        return err("задача не найдена", 404)

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return err("Тело запроса должно быть JSON-объектом", 400)

    title, error = validate_title(data, exclude_id=task_id)
    if error:
        return error

    task["title"] = title
    task["done"] = bool(data.get("done", False))

    return jsonify(task), 200

@app.route("/tasks/<int:task_id>", methods=["PATCH"])
def update_task_patch(task_id):
    task = find_task(task_id)
    if not task:
        return err("задача не найдена", 404)

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return err("Тело запроса должно быть JSON-объектом", 400)

    if "title" in data:
        title, error = validate_title(data, exclude_id=task_id)
        if error:
            return error
        task["title"] = title

    if "done" in data:
        task["done"] = bool(data["done"])

    return jsonify(task), 200

@app.route("/tasks/<int:task_id>", methods=["DELETE"])
def delete_task(task_id):
    global tasks
    task = find_task(task_id)
    if not task:
        return err("задача не найдена", 404)

    tasks = [t for t in tasks if t["id"] != task_id]
    return "", 204

if __name__ == "__main__":
    app.run(debug=True)