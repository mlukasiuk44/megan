# C:\chair_production_system\app\models\user.py
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

from .. import db, login_manager

class Role(db.Model):
    __tablename__ = 'roles'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    users = db.relationship('User', backref='role', lazy='dynamic')
    
    def __repr__(self):
        return f'<Rola {self.name}>'


class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(100), nullable=False)
    role_id = db.Column(db.Integer, db.ForeignKey('roles.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships with foreign_keys specified
    created_projects = db.relationship('Project', 
                                     foreign_keys='Project.created_by',
                                     backref='creator', 
                                     lazy='dynamic')
    
    projects_valued = db.relationship('Project',
                                    foreign_keys='Project.project_value_set_by',
                                    backref='value_setter',
                                    lazy='dynamic')
    
    created_tickets = db.relationship('Ticket', 
                                    foreign_keys='Ticket.created_by',
                                    backref='ticket_creator', 
                                    lazy='dynamic')
    
    assigned_tickets = db.relationship('Ticket', 
                                     foreign_keys='Ticket.assigned_to',
                                     backref='assignee', 
                                     lazy='dynamic')
    
    notifications = db.relationship('Notification', backref='user', lazy='dynamic')
    sent_emails = db.relationship('EmailLog', backref='sender', lazy='dynamic')
    
    # For ProjectPartPrice
    part_prices_set = db.relationship('ProjectPartPrice',
                                    foreign_keys='ProjectPartPrice.created_by',
                                    backref='price_setter',
                                    lazy='dynamic')
    
    @property
    def password(self):
        raise AttributeError('hasło nie jest atrybutem do odczytu')
    
    @password.setter
    def password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def verify_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def is_administrator(self):
        return self.role.name == 'administrator'
    
    def is_manager(self):
        return self.role.name == 'manager'
    
    def is_worker(self):
        return self.role.name == 'worker'
    
    def __repr__(self):
        return f'<Użytkownik {self.username}>'


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))