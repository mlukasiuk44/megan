from .auth import auth_bp
from .admin import admin_bp
from .project import project_bp
from .production import production_bp
from .timeline import timeline_bp
from .teams import teams_bp  # POPRAWIONE: teams_bp zamiast teams_b

# List of all blueprints for easy registration
blueprints = [auth_bp, admin_bp, project_bp, production_bp, timeline_bp, teams_bp]