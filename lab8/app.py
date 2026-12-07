import os
import json
from datetime import datetime
from flask import Flask, render_template, redirect, url_for, flash, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from forms import LoginForm, RegisterForm, PostForm, CategoryForm, TagForm

app = Flask(__name__)
app.config['SECRET_KEY'] = 'super-secret-key-123'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///blog.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Для доступа к этой странице необходимо авторизоваться.'
login_manager.login_message_category = 'warning'

# --- МОДЕЛИ БАЗЫ ДАННЫХ ---

post_tags = db.Table('post_tags',
    db.Column('post_id', db.Integer, db.ForeignKey('post.id'), primary_key=True),
    db.Column('tag_id', db.Integer, db.ForeignKey('tag.id'), primary_key=True)
)

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    posts = db.relationship('Post', backref='author', lazy=True)

class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    posts = db.relationship('Post', backref='category', lazy=True)

class Tag(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)

class Post(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_private = db.Column(db.Boolean, default=False)
    author_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=False)
    tags = db.relationship('Tag', secondary=post_tags, backref=db.backref('posts', lazy='dynamic'))

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

# --- МАРШРУТЫ ---

@app.route('/')
def index():
    # Фильтрация и скрытие приватных постов
    query = Post.query
    
    if not current_user.is_authenticated:
        query = query.filter_by(is_private=False)
        
    # Фильтры
    cat_id = request.args.get('category')
    author_id = request.args.get('author')
    tag_id = request.args.get('tag')

    if cat_id:
        query = query.filter_by(category_id=cat_id)
    if author_id:
        query = query.filter_by(author_id=author_id)
    if tag_id:
        query = query.filter(Post.tags.any(id=tag_id))

    posts = query.order_by(Post.created_at.desc()).all()
    
    # Получаем данные для выпадающих списков фильтров
    categories = Category.query.all()
    authors = User.query.all()
    tags = Tag.query.all()

    return render_template('index.html', posts=posts, categories=categories, authors=authors, tags=tags)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user and check_password_hash(user.password_hash, form.password.data):
            login_user(user)
            return redirect(url_for('index'))
        flash('Неверный логин или пароль', 'danger')
    return render_template('login.html', form=form)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    form = RegisterForm()
    if form.validate_on_submit():
        hashed_pw = generate_password_hash(form.password.data)
        user = User(username=form.username.data, password_hash=hashed_pw)
        db.session.add(user)
        db.session.commit()
        flash('Аккаунт создан! Теперь войдите.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

# CRUD Постов
@app.route('/post/new', methods=['GET', 'POST'])
@login_required
def create_post():
    form = PostForm()
    # Динамически заполняем списки категорий и тегов
    form.category.choices = [(c.id, c.name) for c in Category.query.all()]
    form.tags.choices = [(t.id, t.name) for t in Tag.query.all()]

    if form.validate_on_submit():
        post = Post(
            title=form.title.data,
            content=form.content.data,
            is_private=form.is_private.data,
            author=current_user,
            category_id=form.category.data
        )
        # Добавляем теги
        selected_tags = Tag.query.filter(Tag.id.in_(form.tags.data)).all()
        post.tags = selected_tags
        
        db.session.add(post)
        db.session.commit()
        flash('Пост создан!', 'success')
        return redirect(url_for('index'))
    return render_template('post_form.html', form=form, action="Создать")

@app.route('/post/<int:id>/delete', methods=['POST'])
@login_required
def delete_post(id):
    post = Post.query.get_or_404(id)
    if post.author_id != current_user.id:
        flash('Вы можете удалять только свои посты!', 'danger')
        return redirect(url_for('index'))
    db.session.delete(post)
    db.session.commit()
    flash('Пост удален', 'info')
    return redirect(url_for('index'))

# CRUD Категорий и Тегов (Упрощенно)
@app.route('/category/new', methods=['GET', 'POST'])
@login_required
def create_category():
    form = CategoryForm()
    if form.validate_on_submit():
        if Category.query.filter_by(name=form.name.data).first():
            flash('Категория уже существует', 'danger')
        else:
            db.session.add(Category(name=form.name.data))
            db.session.commit()
            flash('Категория добавлена', 'success')
            return redirect(url_for('index'))
    return render_template('category_form.html', form=form)

@app.route('/tag/new', methods=['GET', 'POST'])
@login_required
def create_tag():
    form = TagForm()
    if form.validate_on_submit():
        if Tag.query.filter_by(name=form.name.data).first():
            flash('Тег уже существует', 'danger')
        else:
            db.session.add(Tag(name=form.name.data))
            db.session.commit()
            flash('Тег добавлен', 'success')
            return redirect(url_for('index'))
    return render_template('tag_form.html', form=form)

# --- ДОПОЛНИТЕЛЬНО: ДАМП И ИМПОРТ ---

@app.route('/dump')
@login_required
def dump_data():
    data = {
        "users": [{"id": u.id, "username": u.username, "password_hash": u.password_hash} for u in User.query.all()],
        "categories": [{"id": c.id, "name": c.name} for c in Category.query.all()],
        "tags": [{"id": t.id, "name": t.name} for t in Tag.query.all()],
        "posts": [{
            "id": p.id, "title": p.title, "content": p.content, 
            "is_private": p.is_private, "author_id": p.author_id, 
            "category_id": p.category_id, "tags": [t.id for t in p.tags]
        } for p in Post.query.all()]
    }
    response = app.response_class(
        response=json.dumps(data, ensure_ascii=False, indent=4),
        status=200,
        mimetype='application/json'
    )
    response.headers["Content-Disposition"] = "attachment; filename=blog_dump.json"
    return response

@app.route('/import', methods=['POST'])
@login_required
def import_data():
    if 'file' not in request.files:
        flash('Файл не выбран', 'danger')
        return redirect(url_for('index'))
    
    file = request.files['file']
    if file.filename == '':
        flash('Файл не выбран', 'danger')
        return redirect(url_for('index'))

    if file and file.filename.endswith('.json'):
        try:
            data = json.load(file)
            # Очистка БД (удаление в правильном порядке из-за Foreign Keys)
            db.session.query(post_tags).delete()
            Post.query.delete()
            Tag.query.delete()
            Category.query.delete()
            User.query.delete()
            db.session.commit()

            # Импорт пользователей
            for u in data.get('users', []):
                db.session.add(User(id=u['id'], username=u['username'], password_hash=u['password_hash']))
            # Импорт категорий
            for c in data.get('categories', []):
                db.session.add(Category(id=c['id'], name=c['name']))
            # Импорт тегов
            for t in data.get('tags', []):
                db.session.add(Tag(id=t['id'], name=t['name']))
            db.session.commit()

            # Импорт постов (с привязкой тегов)
            for p_data in data.get('posts', []):
                post = Post(
                    id=p_data['id'], title=p_data['title'], content=p_data['content'],
                    is_private=p_data['is_private'], author_id=p_data['author_id'], category_id=p_data['category_id']
                )
                post.tags = Tag.query.filter(Tag.id.in_(p_data['tags'])).all()
                db.session.add(post)
            
            db.session.commit()
            flash('Данные успешно импортированы!', 'success')
        except Exception as e:
            db.session.rollback()
            flash(f'Ошибка импорта: {str(e)}', 'danger')
            
    return redirect(url_for('index'))


# Создание БД и стартового администратора
with app.app_context():
    db.create_all()
    if not User.query.filter_by(username='admin').first():
        admin = User(username='admin', password_hash=generate_password_hash('admin123'))
        db.session.add(admin)
        db.session.commit()

if __name__ == '__main__':
    app.run(debug=True)