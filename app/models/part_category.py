# app/models/part_category.py
from .. import db

class PartCategory(db.Model):
    __tablename__ = 'part_categories'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    
    def __repr__(self):
        return f'<Kategoria części {self.name}>'