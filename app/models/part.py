# app/models/part.py - Kompletny model z polem element

from datetime import datetime
from .. import db

# Stałe dla elementów krzesła
PART_ELEMENTS = [
    ('oparcie', 'Oparcie'),
    ('siedzisko', 'Siedzisko'),
    ('noga', 'Noga'),
    ('dodatki', 'Dodatki'),
    ('inne', 'Inne')
]


class PartCategory(db.Model):
    __tablename__ = 'part_categories'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    
    # Relationship
    parts = db.relationship('Part', back_populates='category', lazy='dynamic')
    
    def __repr__(self):
        return f'<PartCategory {self.name}>'


class Part(db.Model):
    __tablename__ = 'parts'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('part_categories.id'))
    supplier_id = db.Column(db.Integer, db.ForeignKey('suppliers.id'), nullable=True)
    description = db.Column(db.Text)
    #stock_quantity = db.Column(db.Integer, default=0)
    price = db.Column(db.Float, default=0.0)
    code = db.Column(db.String(50), unique=True)
    status = db.Column(db.String(20), default='active')
    element = db.Column(db.String(50), default='inne')  # NOWE POLE
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    category = db.relationship('PartCategory', back_populates='parts')
    supplier = db.relationship('Supplier', back_populates='parts')
    model_parts = db.relationship('ModelPart', backref='part', lazy='dynamic')
    project_parts = db.relationship('ProjectPart', backref='part', lazy='dynamic')
    prices = db.relationship('ProjectPartPrice', backref='part', lazy='dynamic')
    
    def get_element_display(self):
        """Zwróć polską nazwę elementu"""
        element_dict = dict(PART_ELEMENTS)
        return element_dict.get(self.element, 'Inne')
    
    def get_status_color(self):
        """Zwróć kolor dla statusu"""
        if self.status == 'active':
            return 'success'
        elif self.status == 'inactive':
            return 'danger'
        return 'secondary'
    
    def __repr__(self):
        return f'<Part {self.name}>'