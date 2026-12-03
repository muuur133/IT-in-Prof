from flask import Blueprint, jsonify, request
from flask_bcrypt import Bcrypt
from models import User, db


auth_bp = Blueprint("auth", __name__, url_prefix="/auth")
bcrypt = Bcrypt()


# Регистрация пользователя
@auth_bp.post("/register")
def register():
    data = request.get_json(silent=True) or {}

    username = str(data.get("username", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    if not username or not email or len(password) < 6:
        return jsonify({"error": "invalid registration data"}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "email already exists"}), 409

    user = User(
        username=username,
        email=email,
        password_hash=bcrypt.generate_password_hash(password).decode("utf-8")
    )

    db.session.add(user)
    db.session.commit()

    return jsonify({
        "id": user.id,
        "username": user.username
    }), 201


# Вход пользователя
@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}

    user = User.query.filter_by(
        email=str(data.get("email", "")).lower()
    ).first()

    if user is None or not bcrypt.check_password_hash(
        user.password_hash, str(data.get("password", ""))
    ):
        return jsonify({"error": "invalid credentials"}), 401

    return jsonify({
        "message": "login successful",
        "user_id": user.id
    })

