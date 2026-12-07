from flask import Flask, render_template, redirect, url_for, flash, session, request
from werkzeug.security import generate_password_hash, check_password_hash
from forms import LoginForm, RegisterForm, load_users, DB_FILE
from datetime import datetime
import json

app = Flask(__name__)
# Секретный ключ нужен для работы сессий (авторизации) и защиты форм от CSRF-атак
app.config['SECRET_KEY'] = 'your-very-secret-key-here'


def save_users(users):
    """Сохранение базы данных пользователей в JSON"""
    with open(DB_FILE, 'w', encoding='utf-8') as f:
        json.dump(users, f, ensure_ascii=False, indent=4)


def init_db():
    """Создание дефолтного администратора, если база пуста"""
    if not load_users():
        users = {
            "admin": {
                "password": generate_password_hash("Admin12345"),
                "registered_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "last_login": None
            }
        }
        save_users(users)
        print("Создан пользователь по умолчанию: admin / Admin12345")


@app.route('/')
def index():
    """Перенаправление в зависимости от статуса авторизации"""
    if 'username' in session:
        return redirect(url_for('register'))
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'username' in session:
        return redirect(url_for('register'))

    form = LoginForm()
    if form.validate_on_submit():
        users = load_users()
        username = form.username.data
        password = form.password.data

        if username in users and check_password_hash(users[username]['password'], password):
            # Успешная авторизация
            session['username'] = username
            
            # Обновляем дату последней авторизации
            users[username]['last_login'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            save_users(users)

            flash('Вы успешно авторизовались!', 'success')
            return redirect(url_for('register'))
        else:
            flash('Неверное имя пользователя или пароль.', 'danger')

    return render_template('login.html', form=form)


@app.route('/logout')
def logout():
    session.pop('username', None)
    flash('Вы вышли из системы.', 'info')
    return redirect(url_for('login'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    # Проверка авторизации (только админ может регистрировать)
    if 'username' not in session:
        flash('Для доступа к этой странице необходимо авторизоваться.', 'warning')
        return redirect(url_for('login'))

    form = RegisterForm()
    if form.validate_on_submit():
        users = load_users()
        username = form.username.data
        password = form.password.data

        # Создание новой учетной записи
        users[username] = {
            "password": generate_password_hash(password),
            "registered_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "last_login": None
        }
        save_users(users)

        flash(f'Пользователь {username} успешно зарегистрирован!', 'success')
        return redirect(url_for('register'))

    return render_template('register.html', form=form)


if __name__ == '__main__':
    init_db()
    app.run(debug=True)