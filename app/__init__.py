# In your app/__init__.py file, update the create_app function to configure CSRF:

from flask import Flask, g
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, current_user
from flask_migrate import Migrate
from flask_mail import Mail
from flask_wtf.csrf import CSRFProtect

from .config import config


# Initialize extensions
db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message_category = 'info'
migrate = Migrate()
mail = Mail()
csrf = CSRFProtect()

def create_app(config_name='default'):
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    config[config_name].init_app(app)

    # Initialize extensions with app
    db.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)
    mail.init_app(app)

    # Initialize CSRF protection
    csrf.init_app(app)
    
    # Configure CSRF to work with AJAX
    app.config['WTF_CSRF_TIME_LIMIT'] = None  # No time limit
    app.config['WTF_CSRF_HEADERS'] = ['X-CSRFToken', 'X-CSRF-Token']

    # Register all blueprints
    from .routes import blueprints
    for blueprint in blueprints:
        app.register_blueprint(blueprint)

    # Add before_request function to set global variables for templates
    @app.before_request
    def before_request():
        g.pending_projects_count = 0
        g.pending_parts_count = 0
        g.delayed_stages_count = 0  # Dodano

        if current_user.is_authenticated:
            from .models import ProductionStage
            g.delayed_stages_count = ProductionStage.query.filter_by(status='delayed').count()
            
            if hasattr(current_user, 'is_administrator') and current_user.is_administrator():
                from .models import Project, ProjectPart
                g.pending_projects_count = Project.query.filter_by(status='submitted').count()
                g.pending_parts_count = ProjectPart.query.filter_by(status='submitted').count()

    # Create database tables if they don't exist (development only)
    with app.app_context():
        try:
            db.create_all()
        except Exception as e:
            app.logger.error(f"Error creating database tables: {str(e)}")

    return app