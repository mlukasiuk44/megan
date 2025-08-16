# app/models/supplier.py
from .. import db


class Supplier(db.Model):
    __tablename__ = 'suppliers'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20))
    contact_person = db.Column(db.String(100))
    notes = db.Column(db.Text)  # Pole na uwagi/komentarze
    
    # Relationships
    parts = db.relationship('Part', back_populates='supplier', lazy='dynamic')
    project_parts = db.relationship('ProjectPart', back_populates='supplier', lazy='dynamic')
    
    def __repr__(self):
        return f'<Supplier {self.name}>'
    
    def get_active_projects_count(self):
        """Zwraca liczbę aktywnych projektów używających części od tego dostawcy"""
        from .project import Project
        
        # Pobierz unikalne ID projektów które mają części od tego dostawcy
        project_ids = db.session.query(ProjectPart.project_id).filter(
            ProjectPart.supplier_id == self.id
        ).distinct().subquery()
        
        # Policz projekty które nie są zarchiwizowane
        count = Project.query.filter(
            Project.id.in_(project_ids),
            Project.is_archived == False
        ).count()
        
        return count
    
    def get_total_parts_ordered(self):
        """Zwraca całkowitą liczbę części zamówionych od tego dostawcy"""
        total = 0
        for project_part in self.project_parts:
            if project_part.status in ['ordered', 'received']:
                total += project_part.required_quantity
        return total
    
    def get_total_parts_value(self):
        """Zwraca całkowitą wartość części od tego dostawcy"""
        total = 0.0
        for part in self.parts:
            if part.price:
                # Suma wartości ze wszystkich projektów
                for project_part in part.project_parts:
                    total += part.price * project_part.required_quantity
        return total
    
    def is_active(self):
        """Sprawdza czy dostawca jest aktywny (ma przypisane części)"""
        return self.parts.count() > 0
    
    def get_recent_projects(self, limit=5):
        """Zwraca ostatnie projekty które używają części od tego dostawcy"""
        from .project import Project
        
        # Pobierz unikalne ID projektów
        project_ids = db.session.query(ProjectPart.project_id).filter(
            ProjectPart.supplier_id == self.id
        ).order_by(ProjectPart.created_at.desc()).limit(limit).subquery()
        
        projects = Project.query.filter(
            Project.id.in_(project_ids)
        ).all()
        
        return projects
    
    def get_most_ordered_parts(self, limit=5):
        """Zwraca najczęściej zamawiane części od tego dostawcy"""
        from sqlalchemy import func
        
        parts_stats = db.session.query(
            Part,
            func.sum(ProjectPart.required_quantity).label('total_quantity'),
            func.count(ProjectPart.id).label('order_count')
        ).join(
            ProjectPart, Part.id == ProjectPart.part_id
        ).filter(
            Part.supplier_id == self.id
        ).group_by(
            Part.id
        ).order_by(
            func.sum(ProjectPart.required_quantity).desc()
        ).limit(limit).all()
        
        return parts_stats