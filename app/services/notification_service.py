from .. import db
from ..models import User, Notification, Role

def notify_admin_about_new_project(project, is_resubmission=False):
    """
    Wysyła powiadomienia do wszystkich administratorów o nowym projekcie.
    
    Args:
        project: Obiekt Project
        is_resubmission: Boolean wskazujący, czy jest to ponowne złożenie
    """
    # Pobierz wszystkich administratorów
    admin_role = Role.query.filter_by(name='administrator').first()
    if not admin_role:
        return
    
    admins = User.query.filter_by(role_id=admin_role.id).all()
    
    # Utwórz powiadomienie dla każdego administratora
    for admin in admins:
        if is_resubmission:
            message = f'Projekt "{project.name}" został ponownie złożony i wymaga zatwierdzenia.'
        else:
            message = f'Nowy projekt "{project.name}" został utworzony i wymaga zatwierdzenia.'
        
        notification = Notification(
            user_id=admin.id,
            message=message
        )
        db.session.add(notification)
    
    db.session.commit()


def notify_project_creator_about_approval(project):
    """
    Wysyła powiadomienie do twórcy projektu o zatwierdzeniu projektu.
    
    Args:
        project: Obiekt Project
    """
    notification = Notification(
        user_id=project.created_by,
        message=f'Twój projekt "{project.name}" został zatwierdzony i jest gotowy do produkcji.'
    )
    db.session.add(notification)
    db.session.commit()


def notify_project_creator_about_rejection(project, reason):
    """
    Wysyła powiadomienie do twórcy projektu o odrzuceniu projektu.
    
    Args:
        project: Obiekt Project
        reason: Powód odrzucenia
    """
    notification = Notification(
        user_id=project.created_by,
        message=f'Twój projekt "{project.name}" został odrzucony. Powód: {reason}'
    )
    db.session.add(notification)
    db.session.commit()


def notify_about_part_order(project, supplier):
    """
    Wysyła powiadomienie do twórcy projektu i menedżerów o zamówieniu części.
    
    Args:
        project: Obiekt Project
        supplier: Obiekt Supplier
    """
    # Powiadom twórcę projektu
    notification = Notification(
        user_id=project.created_by,
        message=f'Części do projektu "{project.name}" zostały zamówione od {supplier.name}.'
    )
    db.session.add(notification)
    
    # Powiadom menedżerów
    manager_role = Role.query.filter_by(name='manager').first()
    if manager_role:
        managers = User.query.filter_by(role_id=manager_role.id).all()
        
        for manager in managers:
            if manager.id != project.created_by:  # Unikaj duplikowania powiadomień
                notification = Notification(
                    user_id=manager.id,
                    message=f'Części do projektu "{project.name}" zostały zamówione od {supplier.name}.'
                )
                db.session.add(notification)
    
    db.session.commit()


def notify_about_project_completion(project):
    """
    Wysyła powiadomienie do twórcy projektu, menedżerów i administratorów o ukończeniu projektu.
    
    Args:
        project: Obiekt Project
    """
    # Pobierz wszystkie role
    admin_role = Role.query.filter_by(name='administrator').first()
    manager_role = Role.query.filter_by(name='manager').first()
    
    # Utwórz powiadomienie dla twórcy projektu
    notification = Notification(
        user_id=project.created_by,
        message=f'Twój projekt "{project.name}" został ukończony. Wszystkie części zostały odebrane.'
    )
    db.session.add(notification)
    
    # Powiadom menedżerów
    if manager_role:
        managers = User.query.filter_by(role_id=manager_role.id).all()
        
        for manager in managers:
            if manager.id != project.created_by:  # Unikaj duplikowania powiadomień
                notification = Notification(
                    user_id=manager.id,
                    message=f'Projekt "{project.name}" został ukończony. Wszystkie części zostały odebrane.'
                )
                db.session.add(notification)
    
    # Powiadom administratorów
    if admin_role:
        admins = User.query.filter_by(role_id=admin_role.id).all()
        
        for admin in admins:
            if admin.id != project.created_by:  # Unikaj duplikowania powiadomień
                notification = Notification(
                    user_id=admin.id,
                    message=f'Projekt "{project.name}" został ukończony. Wszystkie części zostały odebrane.'
                )
                db.session.add(notification)
    
    db.session.commit()