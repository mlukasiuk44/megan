from flask_login import current_user
from .models import Project, ProjectPart

def utility_processor():
    """
    Add utility variables and functions to all templates
    """
    context = {}
    
    # Only add admin-related variables if user is authenticated and is an admin
    if current_user.is_authenticated and hasattr(current_user, 'is_administrator') and current_user.is_administrator():
        pending_projects_count = Project.query.filter_by(status='submitted').count()
        pending_parts_count = ProjectPart.query.filter_by(status='submitted').count()
        
        context.update({
            'pending_projects_count': pending_projects_count,
            'pending_parts_count': pending_parts_count,
            'pending_approvals': pending_projects_count > 0 or pending_parts_count > 0
        })
    else:
        # Default values for non-admins
        context.update({
            'pending_projects_count': 0,
            'pending_parts_count': 0, 
            'pending_approvals': False
        })
    
    return context