# app/models/project_part_price.py
from datetime import datetime
from .. import db

class ProjectPartPrice(db.Model):
    """Model for storing part prices specific to each project - visible only to administrators"""
    __tablename__ = 'project_part_prices'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    part_id = db.Column(db.Integer, db.ForeignKey('parts.id'), nullable=False)
    price = db.Column(db.Float, nullable=False)
    currency = db.Column(db.String(3), default='PLN')
    notes = db.Column(db.Text)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Unique constraint - one price per part per project
    __table_args__ = (
        db.UniqueConstraint('project_id', 'part_id', name='_project_part_price_uc'),
    )
    
    # Relationships
    project = db.relationship('Project', backref='part_prices')
    part = db.relationship('Part', backref='project_prices')
    creator = db.relationship('User', backref='created_project_prices')
    
    def __repr__(self):
        return f'<ProjectPartPrice Project:{self.project_id} Part:{self.part_id} Price:{self.price}>'


class ProjectStatistics(db.Model):
    """Model for storing aggregated project statistics"""
    __tablename__ = 'project_statistics'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), unique=True)
    total_cost = db.Column(db.Float, default=0)
    parts_ordered = db.Column(db.Integer, default=0)
    parts_received = db.Column(db.Integer, default=0)
    completion_days = db.Column(db.Integer)
    calculated_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    project = db.relationship('Project', backref='statistics', uselist=False)
    
    def __repr__(self):
        return f'<ProjectStatistics for Project {self.project_id}>'