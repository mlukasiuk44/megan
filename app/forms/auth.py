from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, BooleanField, SubmitField, HiddenField
from wtforms.validators import DataRequired, Email, EqualTo, Length

class LoginForm(FlaskForm):
    username = StringField('Nazwa użytkownika', validators=[DataRequired()])
    password = PasswordField('Hasło', validators=[DataRequired()])
    remember_me = BooleanField('Zapamiętaj mnie')
    submit = SubmitField('Zaloguj się')
    
    # Dodaj pole csrf_token, jeśli istnieje problem z tokenem CSRF
    csrf_token = HiddenField()


class ResetPasswordRequestForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    submit = SubmitField('Wyślij prośbę o reset hasła')


class ResetPasswordForm(FlaskForm):
    password = PasswordField('Nowe hasło', validators=[
        DataRequired(),
        Length(min=8, message='Hasło musi mieć co najmniej 8 znaków')
    ])
    password2 = PasswordField('Potwierdź hasło', validators=[
        DataRequired(),
        EqualTo('password', message='Hasła muszą być identyczne')
    ])
    submit = SubmitField('Zresetuj hasło')