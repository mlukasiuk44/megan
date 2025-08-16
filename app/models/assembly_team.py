# app/models/assembly_team.py
from datetime import datetime, timedelta
from .. import db

class AssemblyTeam(db.Model):
    """Model ekipy montażowej"""
    __tablename__ = 'assembly_teams'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    leader_name = db.Column(db.String(100))
    leader_phone = db.Column(db.String(20))
    leader_email = db.Column(db.String(100))
    team_size = db.Column(db.Integer, default=2)
    specialization = db.Column(db.String(100))  # np. "montaż kinowy", "sale koncertowe"
    
    # Dane samochodu/transportu
    vehicle_registration = db.Column(db.String(20))
    vehicle_type = db.Column(db.String(50))  # np. "bus", "dostawczy"
    
    # Status i dostępność
    is_active = db.Column(db.Boolean, default=True)
    max_projects_per_month = db.Column(db.Integer, default=10)
    daily_rate = db.Column(db.Numeric(10, 2))  # Stawka dzienna
    
    # Dodatkowe informacje
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relacje
    assignments = db.relationship('AssemblyAssignment', backref='team', lazy='dynamic', cascade='all, delete-orphan')
    
    def is_available(self, start_date, end_date):
        """Sprawdź czy ekipa jest dostępna w danym okresie"""
        conflicting = AssemblyAssignment.query.filter(
            AssemblyAssignment.team_id == self.id,
            AssemblyAssignment.status != 'cancelled',
            db.or_(
                db.and_(
                    AssemblyAssignment.start_date <= start_date,
                    AssemblyAssignment.end_date >= start_date
                ),
                db.and_(
                    AssemblyAssignment.start_date <= end_date,
                    AssemblyAssignment.end_date >= end_date
                ),
                db.and_(
                    AssemblyAssignment.start_date >= start_date,
                    AssemblyAssignment.end_date <= end_date
                )
            )
        ).first()
        
        return conflicting is None
    
    def get_assignments_in_month(self, year, month):
        """Pobierz przydzielenia w danym miesiącu"""
        from calendar import monthrange
        
        start_date = datetime(year, month, 1).date()
        last_day = monthrange(year, month)[1]
        end_date = datetime(year, month, last_day).date()
        
        return AssemblyAssignment.query.filter(
            AssemblyAssignment.team_id == self.id,
            AssemblyAssignment.status != 'cancelled',
            db.or_(
                db.and_(
                    AssemblyAssignment.start_date >= start_date,
                    AssemblyAssignment.start_date <= end_date
                ),
                db.and_(
                    AssemblyAssignment.end_date >= start_date,
                    AssemblyAssignment.end_date <= end_date
                ),
                db.and_(
                    AssemblyAssignment.start_date <= start_date,
                    AssemblyAssignment.end_date >= end_date
                )
            )
        ).all()
    
    def get_workload_percentage(self, year, month):
        """Oblicz procent obciążenia w danym miesiącu"""
        from calendar import monthrange
        
        assignments = self.get_assignments_in_month(year, month)
        if not assignments:
            return 0
        
        total_days = 0
        for assignment in assignments:
            total_days += (assignment.end_date - assignment.start_date).days + 1
        
        working_days = monthrange(year, month)[1] - 8  # Minus weekendy
        if working_days <= 0:
            return 0
            
        return min(100, int((total_days / working_days) * 100))
    
    def get_next_available_date(self):
        """Znajdź najbliższą wolną datę"""
        today = datetime.now().date()
        
        # Sprawdź kolejne 90 dni
        for i in range(90):
            check_date = today + timedelta(days=i)
            if self.is_available(check_date, check_date):
                return check_date
        
        return None
    
    def __repr__(self):
        return f'<AssemblyTeam {self.name}>'


class AssemblyAssignment(db.Model):
    """Przydzielenie ekipy do projektu"""
    __tablename__ = 'assembly_assignments'
    
    id = db.Column(db.Integer, primary_key=True)
    team_id = db.Column(db.Integer, db.ForeignKey('assembly_teams.id'), nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    
    # Terminy montażu
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    
    # Szczegóły montażu
    location = db.Column(db.String(200))
    contact_person = db.Column(db.String(100))
    contact_phone = db.Column(db.String(20))
    
    # Status
    status = db.Column(db.String(50), default='planned')  # planned, confirmed, in_progress, completed, cancelled
    
    # Koszty
    estimated_cost = db.Column(db.Numeric(10, 2))
    actual_cost = db.Column(db.Numeric(10, 2))
    travel_distance_km = db.Column(db.Integer)
    accommodation_required = db.Column(db.Boolean, default=False)
    
    # Notatki i dokumentacja
    notes = db.Column(db.Text)
    assembly_protocol_path = db.Column(db.String(255))  # Ścieżka do protokołu montażu
    photos_path = db.Column(db.String(255))  # Ścieżka do zdjęć z montażu
    
    # Śledzenie czasu
    actual_start_date = db.Column(db.Date)
    actual_end_date = db.Column(db.Date)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    confirmed_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    
    # Relacje
    project = db.relationship('Project', backref='assembly_assignments')
    creator = db.relationship('User', foreign_keys=[created_by])
    
    def get_duration_days(self):
        """Oblicz czas trwania montażu w dniach"""
        if self.start_date and self.end_date:
            return (self.end_date - self.start_date).days + 1
        return 0
    
    def get_status_display(self):
        """Zwróć polską nazwę statusu"""
        status_map = {
            'planned': 'Zaplanowany',
            'confirmed': 'Potwierdzony',
            'in_progress': 'W trakcie',
            'completed': 'Ukończony',
            'cancelled': 'Anulowany'
        }
        return status_map.get(self.status, self.status)
    
    def get_status_color(self):
        """Zwróć kolor dla statusu"""
        color_map = {
            'planned': 'warning',
            'confirmed': 'info',
            'in_progress': 'primary',
            'completed': 'success',
            'cancelled': 'danger'
        }
        return color_map.get(self.status, 'secondary')
    
    def calculate_cost(self):
        """Oblicz szacunkowy koszt montażu"""
        if self.team and self.team.daily_rate:
            days = self.get_duration_days()
            base_cost = float(self.team.daily_rate) * days
            
            # Dodaj koszty dojazdu
            if self.travel_distance_km:
                travel_cost = self.travel_distance_km * 1.5  # 1.5 PLN/km
                base_cost += travel_cost
            
            # Dodaj koszty noclegów
            if self.accommodation_required and days > 1:
                accommodation_cost = 150 * self.team.team_size * (days - 1)  # 150 PLN/osoba/noc
                base_cost += accommodation_cost
            
            return base_cost
        
        return 0
    
    def is_overlapping(self, other_assignment):
        """Sprawdź czy przydzielenie nachodzi na inne"""
        if self.team_id != other_assignment.team_id:
            return False
            
        return not (self.end_date < other_assignment.start_date or 
                   self.start_date > other_assignment.end_date)
    
    def __repr__(self):
        return f'<AssemblyAssignment {self.team.name} - {self.project.name}>'


class AssemblyTeamAvailability(db.Model):
    """Dostępność ekip montażowych (urlopy, święta itp.)"""
    __tablename__ = 'assembly_team_availability'
    
    id = db.Column(db.Integer, primary_key=True)
    team_id = db.Column(db.Integer, db.ForeignKey('assembly_teams.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    is_available = db.Column(db.Boolean, default=True)
    reason = db.Column(db.String(100))  # np. "urlop", "święto", "serwis"
    
    team = db.relationship('AssemblyTeam', backref='availability_records')
    
    __table_args__ = (
        db.UniqueConstraint('team_id', 'date', name='_team_date_uc'),
    )
    
    def __repr__(self):
        return f'<TeamAvailability {self.team_id} - {self.date}>'