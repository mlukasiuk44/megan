#routes/auth.py
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app
from flask_login import login_user, logout_user, current_user, login_required
from werkzeug.urls import url_parse

from .. import db
from ..models import User
from ..forms.auth import LoginForm, ResetPasswordRequestForm, ResetPasswordForm

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    # Jeśli użytkownik jest już zalogowany, przekieruj na stronę główną
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    form = LoginForm()
    
    if request.method == 'POST':
        # Pokaż przesłane dane dla debugowania
        print(f"Dane formularza: {request.form}")
        
        if form.validate_on_submit():
            user = User.query.filter_by(username=form.username.data).first()
            if user is None or not user.verify_password(form.password.data):
                flash('Nieprawidłowa nazwa użytkownika lub hasło', 'danger')
                return redirect(url_for('auth.login'))
            
            login_user(user, remember=form.remember_me.data)
            
            # Przekieruj na stronę, do której użytkownik próbował uzyskać dostęp
            next_page = request.args.get('next')
            if not next_page or url_parse(next_page).netloc != '':
                next_page = url_for('index')
            
            return redirect(next_page)
        else:
            # W przypadku błędów walidacji
            print(f"Błędy formularza: {form.errors}")
            for field, errors in form.errors.items():
                for error in errors:
                    flash(f"Błąd w polu {field}: {error}", 'danger')
    
    # Renderuj stronę logowania
    return render_template('auth/login.html', title='Logowanie', form=form)


@auth_bp.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('auth.login'))


@auth_bp.route('/reset-password-request', methods=['GET', 'POST'])
def reset_password_request():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    form = ResetPasswordRequestForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user:
            # Tutaj byłaby logika wysyłania e-maila z resetem hasła
            flash('Sprawdź swoją skrzynkę e-mail, aby uzyskać instrukcje resetowania hasła', 'info')
        else:
            flash('Nie znaleziono podanego adresu e-mail w naszym systemie', 'warning')
        
        return redirect(url_for('auth.login'))
    
    return render_template('auth/reset_password_request.html', title='Reset hasła', form=form)


@auth_bp.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    # Tutaj byłaby logika weryfikacji tokena
    # user = User.verify_reset_password_token(token)
    # if not user:
    #    return redirect(url_for('index'))
    
    form = ResetPasswordForm()
    if form.validate_on_submit():
        # user.password = form.password.data
        # db.session.commit()
        flash('Twoje hasło zostało zresetowane.', 'success')
        return redirect(url_for('auth.login'))
    
    return render_template('auth/reset_password.html', title='Reset hasła', form=form)