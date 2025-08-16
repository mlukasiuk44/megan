# app/models/chair_model.py - osobny plik dla ChairModel i ModelPart

from datetime import datetime
from .. import db


class ChairModel(db.Model):
    __tablename__ = 'chair_models'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text)
    image_path = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    parts = db.relationship('ModelPart', backref='chair_model', lazy='dynamic')
    projects = db.relationship('Project', backref='chair_model', lazy='dynamic')
    
    def __repr__(self):
        return f'<Model krzesła {self.name}>'


class ModelPart(db.Model):
    __tablename__ = 'model_parts'
    
    id = db.Column(db.Integer, primary_key=True)
    model_id = db.Column(db.Integer, db.ForeignKey('chair_models.id'))
    part_id = db.Column(db.Integer, db.ForeignKey('parts.id'))
    quantity_per_chair = db.Column(db.Integer, nullable=False)
    is_backrest = db.Column(db.Boolean, default=False)
    is_seat = db.Column(db.Boolean, default=False)
    is_leg = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<Część modelu {self.chair_model.name} - {self.part.name}>'
    
    def get_status_display(self):
        """Return Polish translation of status"""
        status_translations = {
            'submitted': 'Złożony',
            'approved': 'Zatwierdzony',
            'ordered': 'Zamówiony',
            'received': 'Otrzymany',
            'completed': 'Ukończony',
            'rejected': 'Odrzucony'
        }
        return status_translations.get(self.status, self.status.capitalize())