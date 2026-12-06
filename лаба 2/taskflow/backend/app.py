import logging
from pathlib import Path

from flask import Flask, jsonify, request

from models import Project, Task, Comment, db
from auth import auth_bp, bcrypt


app = Flask(__name__)

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[
        logging.FileHandler("app.log", encoding="utf-8"),
        logging.StreamHandler()
    ]
)

app.logger.info("TaskFlow started")


# Настройка базы данных SQLite
instance_dir = Path(app.instance_path)
instance_dir.mkdir(parents=True, exist_ok=True)

app.config["SQLALCHEMY_DATABASE_URI"] = (
    f"sqlite:///{instance_dir / 'taskflow.db'}"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False


# Инициализация расширений
db.init_app(app)
bcrypt.init_app(app)


# Подключение Blueprint авторизации
app.register_blueprint(auth_bp)


# Обработчик ошибки 404
@app.errorhandler(404)
def not_found(error):
    app.logger.warning("Page not found")
    return jsonify({"error": "not found"}), 404


# Обработчик ошибки 500
@app.errorhandler(500)
def server_error(error):
    app.logger.exception("Unhandled server error")
    return jsonify({"error": "internal server error"}), 500


# Допустимые статусы задач
ALLOWED_STATUSES = {"open", "in_progress", "done"}


# Создание таблиц базы данных
def init_database():
    with app.app_context():
        db.create_all()


# Преобразование задачи в словарь
def task_to_dict(task):
    return {
        "id": task.id,
        "title": task.title,
        "status": task.status,
        "project_id": task.project_id,
        "created_at": (
            task.created_at.isoformat() if task.created_at else None
        ),
        "updated_at": (
            task.updated_at.isoformat() if task.updated_at else None
        )
    }


# Формирование ответа с ошибкой
def error(message, status):
    return jsonify({"error": message}), status


# Получение списка всех задач
@app.get("/tasks")
def get_tasks():
    tasks = Task.query.all()
    return jsonify([task_to_dict(task) for task in tasks])


# Получение одной задачи
@app.get("/tasks/<int:task_id>")
def get_task(task_id):
    task = db.session.get(Task, task_id)

    if task is None:
        return error("task not found", 404)

    return jsonify(task_to_dict(task))


# Создание задачи
@app.post("/tasks")
def create_task():
    data = request.get_json(silent=True) or {}

    title = str(data.get("title", "")).strip()
    status = data.get("status", "open")
    project_id = data.get("project_id")

    if not title:
        return error("title is required", 400)

    if status not in ALLOWED_STATUSES:
        return error("invalid status", 400)

    if project_id is None:
        return error("project_id is required", 400)

    project = db.session.get(Project, project_id)

    if project is None:
        return error("project not found", 404)

    task = Task(
        title=title,
        status=status,
        project_id=project_id
    )

    db.session.add(task)
    db.session.commit()

    return jsonify(task_to_dict(task)), 201


# Обновление задачи
@app.put("/tasks/<int:task_id>")
def update_task(task_id):
    task = db.session.get(Task, task_id)

    if task is None:
        return error("task not found", 404)

    data = request.get_json(silent=True) or {}

    if "title" in data:
        title = str(data["title"]).strip()

        if not title:
            return error("title is required", 400)

        task.title = title

    if "status" in data:
        if data["status"] not in ALLOWED_STATUSES:
            return error("invalid status", 400)

        task.status = data["status"]

    if "project_id" in data:
        project = db.session.get(Project, data["project_id"])

        if project is None:
            return error("project not found", 404)

        task.project_id = data["project_id"]

    db.session.commit()

    return jsonify(task_to_dict(task))


# Удаление задачи
@app.delete("/tasks/<int:task_id>")
def delete_task(task_id):
    task = db.session.get(Task, task_id)

    if task is None:
        return error("task not found", 404)

    db.session.delete(task)
    db.session.commit()

    return "", 204


# Создание проекта
@app.post("/projects")
def create_project():
    data = request.get_json(silent=True) or {}

    name = str(data.get("name", "")).strip()

    if not name:
        return error("name is required", 400)

    project = Project(name=name)

    db.session.add(project)
    db.session.commit()

    return jsonify({
        "id": project.id,
        "name": project.name
    }), 201


# Получение задач проекта
@app.get("/projects/<int:project_id>/tasks")
def project_tasks(project_id):
    project = db.session.get(Project, project_id)

    if project is None:
        return error("project not found", 404)

    return jsonify([
        task_to_dict(task) for task in project.tasks
    ])


# Добавление комментария к задаче
@app.post("/tasks/<int:task_id>/comments")
def add_comment(task_id):
    task = db.session.get(Task, task_id)

    data = request.get_json(silent=True) or {}
    text = str(data.get("text", "")).strip()

    if task is None:
        return error("task not found", 404)

    if not text:
        return error("text is required", 400)

    comment = Comment(text=text, task_id=task_id)

    db.session.add(comment)
    db.session.commit()

    return jsonify({
        "id": comment.id,
        "text": comment.text
    }), 201


# Получение комментариев задачи
@app.get("/tasks/<int:task_id>/comments")
def get_comments(task_id):
    task = db.session.get(Task, task_id)

    if task is None:
        return error("task not found", 404)

    return jsonify([
        {"id": comment.id, "text": comment.text}
        for comment in task.comments
    ])


# Запуск приложения
if __name__ == "__main__":
    init_database()
    app.run(debug=False)
