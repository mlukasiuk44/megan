# C:\chair_production_system\app\models\project.py
from datetime import datetime
from decimal import Decimal
from .. import db

class Project(db.Model):
    __tablename__ = 'projects'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    model_id = db.Column(db.Integer, db.ForeignKey('chair_models.id'))
    model = db.relationship('ChairModel')
    quantity = db.Column(db.Integer, nullable=False)
    assembly_required = db.Column(db.Boolean, default=False)
    image_path = db.Column(db.String(255))
    hall_plan_path = db.Column(db.String(255))
    deadline = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(50), default='submitted')
    priority = db.Column(db.String(20), default='normal')
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_archived = db.Column(db.Boolean, default=False)
    archived_at = db.Column(db.DateTime)
    
    # Wartość projektu
    project_value = db.Column(db.Float)
    project_value_currency = db.Column(db.String(3), default='PLN')
    project_value_notes = db.Column(db.Text)
    project_value_set_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    project_value_set_at = db.Column(db.DateTime)
    
    # Nowe pola z bazy danych
    client_name = db.Column(db.String(200))
    quantity_1person = db.Column(db.Integer, default=0)
    quantity_2person = db.Column(db.Integer, default=0)
    quantity_straponteny = db.Column(db.Integer, default=0)
    hall_slope_percentage = db.Column(db.Integer, default=0)
    mounting_to_floor = db.Column(db.Boolean, default=True)
    technical_drawing_path = db.Column(db.String(255))
    additional_notes = db.Column(db.Text)
    
    # Pola do zarządzania zatwierdzeniem
    approved_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    approved_at = db.Column(db.DateTime)
    rejected_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    rejected_at = db.Column(db.DateTime)
    rejection_reason = db.Column(db.Text)
    
    # Relationships
    parts = db.relationship('ProjectPart', backref='project', lazy='dynamic', cascade='all, delete-orphan')
    manual_parts = db.relationship('ProjectManualPart', backref='project', lazy='dynamic', cascade='all, delete-orphan')
    tickets = db.relationship('Ticket', backref='project', lazy='dynamic', cascade='all, delete-orphan')
    part_prices = db.relationship('ProjectPartPrice', backref='project', lazy='dynamic', cascade='all, delete-orphan')
    statistics = db.relationship('ProjectStatistics', backref='project', uselist=False, cascade='all, delete-orphan')
    configuration = db.relationship('ProjectConfiguration', backref='project', uselist=False, cascade='all, delete-orphan')
    
    # Note: The creator and value_setter relationships are defined in the User model
    
    
    def completion_percentage(self):
        """Oblicz procent otrzymanych części w stosunku do wymaganych"""
        total_required = sum([part.required_quantity for part in self.parts])
        total_received = sum([part.received_quantity for part in self.parts])
        
        if total_required == 0:
            return 0
            
        return int((total_received / total_required) * 100)
    
    def ordering_percentage(self):
        """Oblicz procent zamówionych części w stosunku do wymaganych"""
        total_parts = self.parts.count()
        if total_parts == 0:
            return 0
            
        ordered_parts = self.parts.filter(ProjectPart.status.in_(['ordered', 'received'])).count()
        return int((ordered_parts / total_parts) * 100)
    
    def calculate_total_cost(self):
        """Oblicz całkowity koszt projektu na podstawie cen części"""
        total = Decimal('0.00')
        for part in self.parts:
            price_entry = ProjectPartPrice.query.filter_by(
                project_id=self.id,
                part_id=part.part_id
            ).first()
            if price_entry and price_entry.price:
                total += Decimal(str(price_entry.price * part.required_quantity))
        return float(total)
    
    def update_statistics(self):
        """Aktualizuj statystyki projektu"""
        total_cost = self.calculate_total_cost()
        parts_ordered = self.parts.filter(ProjectPart.status.in_(['ordered', 'received'])).count()
        parts_received = self.parts.filter_by(status='received').count()
        
        # Calculate completion days if project is completed
        completion_days = None
        if self.status == 'completed' and self.created_at:
            completion_days = (datetime.now() - self.created_at).days
        
        # Update or create statistics
        stats = self.statistics
        if not stats:
            stats = ProjectStatistics(project_id=self.id)
            db.session.add(stats)
        
        stats.total_cost = total_cost
        stats.parts_ordered = parts_ordered
        stats.parts_received = parts_received
        stats.completion_days = completion_days
        stats.calculated_at = datetime.utcnow()
        
        db.session.commit()
    
    def get_part_price(self, part_id):
        """Pobierz cenę części dla tego projektu"""
        price_entry = ProjectPartPrice.query.filter_by(
            project_id=self.id,
            part_id=part_id
        ).first()
        return price_entry.price if price_entry else None
    
    def get_status_display(self):
        """Return Polish translation of status"""
        status_translations = {
            'submitted': 'Złożony',
            'approved': 'Zatwierdzony',
            'in_progress': 'W trakcie',
            'completed': 'Ukończony',
            'rejected': 'Odrzucony'
        }
        return status_translations.get(self.status, self.status.capitalize())

    def get_priority_display(self):
        """Return Polish translation of priority"""
        priority_translations = {
            'normal': 'Normalny',
            'urgent': 'Pilny',
            'very_urgent': 'Bardzo pilny'
        }
        return priority_translations.get(self.priority, self.priority.capitalize())
    
    def get_priority_class(self):
        """Zwróć klasę CSS dla priorytetu"""
        priority_classes = {
            'normal': 'priority-normal',
            'urgent': 'priority-urgent',
            'very_urgent': 'priority-very-urgent'
        }
        return priority_classes.get(self.priority, 'priority-normal')
    
    def days_until_deadline(self):
        """Oblicz liczbę dni do terminu"""
        if self.deadline:
            delta = self.deadline - datetime.now().date()
            return delta.days
        return None
    
    def is_overdue(self):
        """Sprawdź czy projekt jest po terminie"""
        if self.deadline and self.status not in ['completed', 'rejected']:
            return self.deadline < datetime.now().date()
        return False
    
    def has_unread_tickets(self):
        """Sprawdź czy są nieprzeczytane zgłoszenia"""
        return self.tickets.filter_by(is_read=False).count() > 0
    
    def get_unread_tickets_count(self):
        """Zwróć liczbę nieprzeczytanych zgłoszeń"""
        return self.tickets.filter_by(is_read=False).count()
    
    def open_tickets_count(self):
        """Zwróć liczbę otwartych zgłoszeń"""
        return self.tickets.filter_by(status='open').count()
    
    def critical_tickets_count(self):
        """Zwróć liczbę krytycznych zgłoszeń"""
        return self.tickets.filter_by(priority='critical', status='open').count()
    def get_status_color(self):
        """Return Bootstrap color class for status"""
        colors = {
            'submitted': 'warning',
            'approved': 'success',
            'rejected': 'danger',
            'in_progress': 'info',
            'completed': 'primary'
        }
        return colors.get(self.status, 'secondary')

    def get_priority_color(self):
        """Return Bootstrap color class for priority"""
        colors = {
            'normal': 'success',
            'urgent': 'warning',
            'very_urgent': 'danger'
        }
        return colors.get(self.priority, 'secondary')
    
    def __repr__(self):
        return f'<Projekt {self.name}>'
    
    # Dodaj te metody do klasy Project w models/project.py:

def get_status_color(self):
    """Return Bootstrap color class for status"""
    colors = {
        'submitted': 'warning',
        'approved': 'success',
        'rejected': 'danger',
        'in_progress': 'info',
        'completed': 'primary'
    }
    return colors.get(self.status, 'secondary')

def get_priority_color(self):
    """Return Bootstrap color class for priority"""
    colors = {
        'normal': 'success',
        'urgent': 'warning',
        'very_urgent': 'danger'
    }
    return colors.get(self.priority, 'secondary')

def is_overdue(self):
    """Check if project is overdue"""
    from datetime import datetime
    return datetime.utcnow().date() > self.deadline

def ordering_percentage(self):
    """Calculate percentage of parts that have been ordered"""
    # Import tutaj aby uniknąć circular imports
    from sqlalchemy import and_, or_
    from ..models import ProjectPart
    
    total_parts = db.session.query(db.func.count(ProjectPart.id)).filter(
        and_(
            ProjectPart.project_id == self.id,
            ProjectPart.status != 'submitted',
            ProjectPart.status != 'rejected'
        )
    ).scalar() or 0
    
    if total_parts == 0:
        return 0
    
    ordered_parts = db.session.query(db.func.count(ProjectPart.id)).filter(
        and_(
            ProjectPart.project_id == self.id,
            or_(ProjectPart.status == 'ordered', ProjectPart.status == 'received')
        )
    ).scalar() or 0
    
    return int((ordered_parts / total_parts) * 100)

def get_unread_tickets_count(self):
    """Get count of unread tickets"""
    from sqlalchemy import and_
    from ..models import Ticket
    
    return db.session.query(db.func.count(Ticket.id)).filter(
        and_(
            Ticket.project_id == self.id,
            Ticket.is_read == False
        )
    ).scalar() or 0

def completion_percentage(self):
    """Calculate overall project completion percentage"""
    from sqlalchemy import and_
    from ..models import ProjectPart
    
    total_parts = db.session.query(db.func.count(ProjectPart.id)).filter(
        and_(
            ProjectPart.project_id == self.id,
            ProjectPart.status != 'submitted',
            ProjectPart.status != 'rejected'
        )
    ).scalar() or 0
    
    if total_parts == 0:
        return 0
    
    completed_parts = db.session.query(db.func.count(ProjectPart.id)).filter(
        and_(
            ProjectPart.project_id == self.id,
            ProjectPart.status == 'received'
        )
    ).scalar() or 0
    
    return int((completed_parts / total_parts) * 100)

class ProjectConfiguration(db.Model):
    """Szczegółowa konfiguracja projektu"""
    __tablename__ = 'project_configurations'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False, unique=True)
    
    # Zagłówek
    has_headrest = db.Column(db.Boolean, default=False)
    
    # Siedzisko
    seat_type = db.Column(db.String(20))
    seat_foam_type = db.Column(db.String(50))
    seat_frame = db.Column(db.Boolean, default=False)
    seat_cover = db.Column(db.String(20))
    seat_width = db.Column(db.Integer)
    seat_depth = db.Column(db.Integer)
    
    # Oparcie
    backrest_height = db.Column(db.Integer)
    backrest_type = db.Column(db.String(20))
    backrest_foam_type = db.Column(db.String(50))
    backrest_frame = db.Column(db.Boolean, default=False)
    backrest_cover = db.Column(db.String(20))
    
    # Tkanina i przeszycia
    fabric_type = db.Column(db.String(100))
    stitching_pattern = db.Column(db.Text)
    
    # Podłokietniki
    armrest_type = db.Column(db.String(50))
    armrest_insert = db.Column(db.Boolean, default=False)
    
    # Akcesoria
    side_panels = db.Column(db.String(20))
    cup_holders = db.Column(db.String(20))
    has_table = db.Column(db.Boolean, default=False)
    has_writing_pad = db.Column(db.Boolean, default=False)
    
    # Kolory
    metal_color = db.Column(db.String(50))
    wood_color = db.Column(db.String(50))
    
    # Wysokość całkowita
    total_height = db.Column(db.Integer)
    
    # Numeracja miejsc
    has_seat_numbers = db.Column(db.Boolean, default=False)
    seat_number_type = db.Column(db.String(20))
    seat_number_location = db.Column(db.String(50))
    
    # Numeracja rzędów
    has_row_numbers = db.Column(db.Boolean, default=False)
    row_number_type = db.Column(db.String(20))
    row_number_location = db.Column(db.String(50))
    
    # Metoda numeracji
    numeration_method = db.Column(db.String(50))
    numeration_color = db.Column(db.String(50))
    
    # Spowalniacz
    has_retarder = db.Column(db.Boolean, default=False)
    retarder_type = db.Column(db.String(50))
    
    # NOWE POLE - Ręczna specyfikacja części
    manual_parts_specification = db.Column(db.Text)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<Konfiguracja projektu {self.project_id}>'


# Dodaj te klasy do models/project.py

class ProjectPart(db.Model):
    __tablename__ = 'project_parts'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'))
    part_id = db.Column(db.Integer, db.ForeignKey('parts.id'))
    supplier_id = db.Column(db.Integer, db.ForeignKey('suppliers.id'), nullable=True)
    required_quantity = db.Column(db.Integer, nullable=False)
    received_quantity = db.Column(db.Integer, default=0)
    ordered_quantity = db.Column(db.Integer, default=0)  # NOWE
    selected_for_order = db.Column(db.Boolean, default=False)  # NOWE
    status = db.Column(db.String(50), default='approved')
    order_date = db.Column(db.DateTime)
    received_date = db.Column(db.DateTime)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships - używamy back_populates zamiast backref dla supplier
    supplier = db.relationship('Supplier', back_populates='project_parts')
    
    def completion_percentage(self):
        """Oblicz procent otrzymanych części w stosunku do wymaganych"""
        if self.required_quantity == 0:
            return 0
        return int((self.received_quantity / self.required_quantity) * 100)
    
    def ordering_percentage(self):
        """Oblicz procent zamówionych części"""
        if self.required_quantity == 0:
            return 0
        return int((self.ordered_quantity / self.required_quantity) * 100)
    
    def get_status_display(self):
        """Return Polish translation of status"""
        status_translations = {
            'pending': 'Oczekujące',
            'submitted': 'Złożony',
            'approved': 'Zatwierdzony',
            'ordered': 'Zamówiony',
            'received': 'Otrzymany',
            'completed': 'Ukończony',
            'rejected': 'Odrzucony'
        }
        return status_translations.get(self.status, self.status.capitalize())
    
    def get_status_color(self):
        """Return Bootstrap color class for part status"""
        colors = {
            'pending': 'secondary',
            'submitted': 'warning',
            'approved': 'info',
            'ordered': 'primary',
            'received': 'success',
            'rejected': 'danger'
        }
        return colors.get(self.status, 'secondary')
    
    def get_price(self):
        """Pobierz cenę tej części dla tego projektu"""
        price_entry = ProjectPartPrice.query.filter_by(
            project_id=self.project_id,
            part_id=self.part_id
        ).first()
        return price_entry.price if price_entry else None
    
    def get_total_cost(self):
        """Oblicz całkowity koszt dla wymaganej ilości"""
        price = self.get_price()
        if price:
            return price * self.required_quantity
        return None
    
    def __repr__(self):
        return f'<Część projektu {self.project.name} - {self.part.name}>'


class ProjectManualPart(db.Model):
    """Ręcznie dodawane części do projektu"""
    __tablename__ = 'project_manual_parts'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    part_name = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(100))
    element = db.Column(db.String(50), default='inne')  # NOWE
    supplier_name = db.Column(db.String(200))
    required_quantity = db.Column(db.Integer, nullable=False)
    received_quantity = db.Column(db.Integer, default=0)
    ordered_quantity = db.Column(db.Integer, default=0)  # NOWE
    selected_for_order = db.Column(db.Boolean, default=False)  # NOWE
    unit_price = db.Column(db.Float)
    status = db.Column(db.String(50), default='approved')
    order_date = db.Column(db.DateTime)
    received_date = db.Column(db.DateTime)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    # NOTE: Relationship is defined in Project model via backref
    # No need to define it here again
    
    def completion_percentage(self):
        """Oblicz procent otrzymanych części w stosunku do wymaganych"""
        if self.required_quantity == 0:
            return 0
        return int((self.received_quantity / self.required_quantity) * 100)
    
    def ordering_percentage(self):
        """Oblicz procent zamówionych części"""
        if self.required_quantity == 0:
            return 0
        return int((self.ordered_quantity / self.required_quantity) * 100)
    
    def get_element_display(self):
        """Zwróć polską nazwę elementu"""
        from .part import PART_ELEMENTS  # Import tutaj aby uniknąć circular import
        element_dict = dict(PART_ELEMENTS)
        return element_dict.get(self.element, 'Inne')
    
    def get_status_display(self):
        """Return Polish translation of status"""
        status_translations = {
            'pending': 'Oczekujące',
            'submitted': 'Złożony',
            'approved': 'Zatwierdzony',
            'ordered': 'Zamówiony',
            'received': 'Otrzymany',
            'completed': 'Ukończony',
            'rejected': 'Odrzucony'
        }
        return status_translations.get(self.status, self.status.capitalize())
    
    def get_status_color(self):
        """Return Bootstrap color class for status"""
        colors = {
            'pending': 'secondary',
            'submitted': 'warning',
            'approved': 'info',
            'ordered': 'primary',
            'received': 'success',
            'rejected': 'danger'
        }
        return colors.get(self.status, 'secondary')
    
    def get_total_cost(self):
        """Oblicz całkowity koszt"""
        if self.unit_price and self.required_quantity:
            return self.unit_price * self.required_quantity
        return 0
    
    def __repr__(self):
        return f'<Ręczna część {self.part_name} w projekcie {self.project_id}>'

class ProjectPartPrice(db.Model):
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
    
    # Add unique constraint
    __table_args__ = (
        db.UniqueConstraint('project_id', 'part_id', name='_project_part_price_uc'),
    )
    
    def __repr__(self):
        return f'<Cena części {self.part_id} w projekcie {self.project_id}: {self.price} {self.currency}>'


class ProjectStatistics(db.Model):
    __tablename__ = 'project_statistics'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), unique=True)
    total_cost = db.Column(db.Float)
    parts_ordered = db.Column(db.Integer)
    parts_received = db.Column(db.Integer)
    completion_days = db.Column(db.Integer)
    calculated_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<Statystyki projektu {self.project_id}>'


class Notification(db.Model):
    __tablename__ = 'notifications'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    message = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<Powiadomienie {self.id}>'


class EmailTemplate(db.Model):
    __tablename__ = 'email_templates'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    subject = db.Column(db.String(255), nullable=False)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    sent_emails = db.relationship('EmailLog', backref='template', lazy='dynamic')
    
    def __repr__(self):
        return f'<Szablon e-mail {self.name}>'


class EmailLog(db.Model):
    __tablename__ = 'email_log'
    
    id = db.Column(db.Integer, primary_key=True)
    template_id = db.Column(db.Integer, db.ForeignKey('email_templates.id'))
    recipient = db.Column(db.String(100), nullable=False)
    subject = db.Column(db.String(255), nullable=False)
    body = db.Column(db.Text, nullable=False)
    sent_at = db.Column(db.DateTime, default=datetime.utcnow)
    sent_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    def __repr__(self):
        return f'<Log e-mail {self.id}>'



# Dodaj te klasy do models/project.py lub utwórz nowy plik models/parts_order.py

class PartsOrder(db.Model):
    """Zamówienia części wymagające zatwierdzenia"""
    __tablename__ = 'parts_orders'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    supplier_name = db.Column(db.String(200), nullable=False)
    supplier_email = db.Column(db.String(200))
    status = db.Column(db.String(50), default='pending')
    order_number = db.Column(db.String(50))
    total_value = db.Column(db.Numeric(15, 2))  # Zwiększone z 10,2
    notes = db.Column(db.Text)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    approved_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    approved_at = db.Column(db.DateTime)
    sent_at = db.Column(db.DateTime)
    
    # RELACJE - DODAJ TE LINIE
    project = db.relationship('Project', backref='parts_orders', foreign_keys=[project_id])
    creator = db.relationship('User', foreign_keys=[created_by], backref='created_orders')
    approver = db.relationship('User', foreign_keys=[approved_by], backref='approved_orders')
    items = db.relationship('PartsOrderItem', backref='order', cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<PartsOrder {self.id}>'


class PartsOrderItem(db.Model):
    """Pozycje w zamówieniach części"""
    __tablename__ = 'parts_order_items'
    
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('parts_orders.id'), nullable=False)
    part_type = db.Column(db.String(20), nullable=False)
    part_id = db.Column(db.Integer, nullable=False)
    part_name = db.Column(db.String(200), nullable=False)
    quantity_ordered = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Numeric(10, 2))
    total_price = db.Column(db.Numeric(10, 2))
    
    def get_standard_part(self):
        """Pobierz część standardową"""
        if self.part_type == 'standard':
            return ProjectPart.query.get(self.part_id)
        return None
    
    def get_manual_part(self):
        """Pobierz część ręczną"""
        if self.part_type == 'manual':
            return ProjectManualPart.query.get(self.part_id)
        return None
    
    def __repr__(self):
        return f'<PartsOrderItem {self.id}>'