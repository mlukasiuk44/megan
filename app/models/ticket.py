# C:\chair_production_system\app\models\ticket.py
from datetime import datetime
from .. import db

class Ticket(db.Model):
    __tablename__ = 'tickets'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'))
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    status = db.Column(db.String(50), default='open')  # open, in_progress, closed
    priority = db.Column(db.String(20), default='normal')  # low, normal, high, critical
    assigned_to = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    closed_at = db.Column(db.DateTime)
    is_read = db.Column(db.Boolean, default=False)
    
    # Relationships - używamy backref zdefiniowanych w modelu User
    # Relacje creator i assignee są już zdefiniowane przez backref w User
    history = db.relationship('TicketHistory', backref='ticket', lazy='dynamic', cascade='all, delete-orphan')
    
    @property
    def creator(self):
        """Getter dla kompatybilności z szablonami - zwraca ticket_creator"""
        return self.ticket_creator
    
    @property
    def assignee(self):
        """Getter dla kompatybilności z szablonami - zwraca ticket_assignee"""
        return self.ticket_assignee
    
    def get_status_display(self):
        """Zwróć czytelną nazwę statusu"""
        status_names = {
            'open': 'Otwarty',
            'in_progress': 'W trakcie',
            'closed': 'Zamknięty'
        }
        return status_names.get(self.status, 'Nieznany')
    
    def get_priority_display(self):
        """Zwróć czytelną nazwę priorytetu"""
        priority_names = {
            'low': 'Niski',
            'normal': 'Normalny',
            'high': 'Wysoki',
            'critical': 'Krytyczny'
        }
        return priority_names.get(self.priority, 'Normalny')
    
    def get_priority_class(self):
        """Zwróć klasę CSS dla priorytetu"""
        priority_classes = {
            'low': 'text-secondary',
            'normal': 'text-primary',
            'high': 'text-warning',
            'critical': 'text-danger'
        }
        return priority_classes.get(self.priority, 'text-primary')
    
    def get_status_color(self):
        """Return Bootstrap color class for ticket status"""
        colors = {
            'open': 'danger',
            'in_progress': 'warning',
            'closed': 'success'
        }
        return colors.get(self.status, 'secondary')

    def get_priority_color(self):
        """Return Bootstrap color class for ticket priority"""
        colors = {
            'low': 'success',
            'normal': 'primary',
            'high': 'warning',
            'critical': 'danger'
        }
        return colors.get(self.priority, 'secondary')
    
    def add_history(self, user_id, action, details=None):
        """Dodaj wpis do historii zgłoszenia"""
        history_entry = TicketHistory(
            ticket_id=self.id,
            user_id=user_id,
            action=action,
            details=details
        )
        db.session.add(history_entry)
        return history_entry
    
    def __repr__(self):
        return f'<Ticket {self.id}: {self.title}>'


class TicketHistory(db.Model):
    __tablename__ = 'ticket_history'
    
    id = db.Column(db.Integer, primary_key=True)
    ticket_id = db.Column(db.Integer, db.ForeignKey('tickets.id'))
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    action = db.Column(db.String(50), nullable=False)  # created, status_changed, assigned, commented, closed
    details = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    user = db.relationship('User')
    
    def get_action_display(self):
        """Zwróć czytelny opis akcji"""
        action_names = {
            'created': 'utworzył zgłoszenie',
            'status_changed': 'zmienił status',
            'assigned': 'przypisał zgłoszenie',
            'commented': 'dodał komentarz',
            'closed': 'zamknął zgłoszenie'
        }
        return action_names.get(self.action, self.action)
    
    def __repr__(self):
        return f'<TicketHistory {self.id}: {self.action}>'