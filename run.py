import os
from datetime import datetime
from flask import redirect, url_for, render_template, request, flash
from flask_login import login_user
from app import create_app, db
from app.models import User, Role, Part, PartCategory, Supplier, ChairModel, ModelPart, Project, ProjectPart, Ticket, Notification, EmailTemplate, EmailLog

app = create_app(os.getenv('FLASK_CONFIG') or 'default')

@app.shell_context_processor
def make_shell_context():
    return {
        'db': db,
        'User': User,
        'Role': Role,
        'Part': Part,
        'PartCategory': PartCategory,
        'Supplier': Supplier,
        'ChairModel': ChairModel,
        'ModelPart': ModelPart,
        'Project': Project,
        'ProjectPart': ProjectPart,
        'Ticket': Ticket,
        'Notification': Notification,
        'EmailTemplate': EmailTemplate,
        'EmailLog': EmailLog
    }

@app.route('/')
def index():
    """Redirect to projects list or login page"""
    from flask_login import current_user
    if current_user.is_authenticated:
        return redirect(url_for('project.list'))
    return redirect(url_for('auth.login'))

@app.route('/test')
def test():
    """Test route to check template loading"""
    return render_template('test.html')

@app.route('/debug')
def debug():
    """Debug route to check template inheritance"""
    return render_template('debug.html', now=datetime.now())

# Awaryjny route logowania bez CSRF (tylko do debugowania)
@app.route('/emergency-login', methods=['GET', 'POST'])
def emergency_login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        if user and user.verify_password(password):
            login_user(user)
            flash('Logged in successfully!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Invalid username or password', 'danger')
    
    return render_template('auth/login_simple.html')

if __name__ == '__main__':
    app.run(host="0.0.0.0", port=5000, debug=True)
