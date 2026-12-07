from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField
from wtforms.validators import DataRequired, Length, ValidationError, EqualTo
import json
import os

DB_FILE = 'users.json'

def load_users():
    if not os.path.exists(DB_FILE):
        return {}
    with open(DB_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)

class LoginForm(FlaskForm):
    username = StringField('Имя пользователя', validators=[DataRequired()])
    password = PasswordField('Пароль', validators=[DataRequired()])
    submit = SubmitField('Войти')


class RegisterForm(FlaskForm):
    username = StringField('Имя пользователя (логин)', validators=[DataRequired(), Length(min=3, max=20)])
    password = PasswordField('Пароль', validators=[DataRequired()])
    confirm_password = PasswordField('Повторите пароль', 
                                     validators=[DataRequired(), EqualTo('password', message='Пароли должны совпадать')])
    submit = SubmitField('Зарегистрировать')

    # Валидация сложности пароля
    def validate_password(self, password):
        pwd = password.data
        if len(pwd) < 8:
            raise ValidationError('Пароль должен содержать минимум 8 символов.')
        if not any(char.isdigit() for char in pwd):
            raise ValidationError('Пароль должен содержать хотя бы одну цифру.')
        if not any(char.isalpha() for char in pwd):
            raise ValidationError('Пароль должен содержать хотя бы одну букву.')

    # Валидация уникальности логина
    def validate_username(self, username):
        users = load_users()
        if username.data in users:
            raise ValidationError('Пользователь с таким именем уже существует.')