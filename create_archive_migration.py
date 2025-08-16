# create_archive_migration.py
# Uruchom ten skrypt w katalogu głównym projektu

from app import create_app, db
from app.models import Project
from sqlalchemy import inspect, text

app = create_app()

with app.app_context():
    # Sprawdź czy kolumny już istnieją
    inspector = inspect(db.engine)
    columns = [col['name'] for col in inspector.get_columns('projects')]
    
    if 'is_archived' not in columns:
        print("Dodaję kolumnę is_archived...")
        with db.engine.connect() as conn:
            conn.execute(text("ALTER TABLE projects ADD COLUMN is_archived BOOLEAN DEFAULT FALSE"))
            conn.commit()
        print("Kolumna is_archived została dodana.")
    else:
        print("Kolumna is_archived już istnieje.")
    
    if 'archived_at' not in columns:
        print("Dodaję kolumnę archived_at...")
        with db.engine.connect() as conn:
            conn.execute(text("ALTER TABLE projects ADD COLUMN archived_at TIMESTAMP"))
            conn.commit()
        print("Kolumna archived_at została dodana.")
    else:
        print("Kolumna archived_at już istnieje.")
    
    print("\nSprawdzam obecne projekty...")
    projects = Project.query.all()
    for project in projects:
        print(f"Projekt: {project.name}, is_archived: {getattr(project, 'is_archived', 'BRAK KOLUMNY')}")
    
    print("\nMigracja zakończona!")