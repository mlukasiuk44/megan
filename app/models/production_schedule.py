# models/production_schedule.py
from .. import db
from datetime import datetime, timedelta, date

class ProductionSchedule(db.Model):
    __tablename__ = 'production_schedules'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    status = db.Column(db.String(50), default='draft')
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    # Relacje
    project = db.relationship('Project', backref=db.backref('schedule', uselist=False))
    stages = db.relationship('ProductionStage', backref='schedule', lazy='dynamic', cascade='all, delete-orphan')
    
    # Stałe statusów - must match database CHECK constraint
    STATUSES = ['draft', 'confirmed', 'in_progress', 'completed', 'cancelled']
    
    def _add_working_days(self, start_date, days_to_add):
        """Dodaje dni robocze do daty, pomijając weekendy i święta"""
        current_date = start_date
        days_added = 0
        
        while days_added < days_to_add:
            current_date = current_date + timedelta(days=1)
            # Sprawdź czy to dzień roboczy
            if ProductionCalendar.is_workday(current_date):
                days_added += 1
        
        return current_date
    
    def get_progress_percentage(self):
        """Oblicza procentowy postęp harmonogramu"""
        if not self.stages.count():
            return 0
        completed = self.stages.filter_by(status='completed').count()
        return int((completed / self.stages.count()) * 100)
    
    def check_delays(self):
        """Sprawdza opóźnienia w harmonogramie"""
        delays = []
        today = datetime.now().date()
        
        for stage in self.stages:
            if stage.status not in ['completed', 'on_hold'] and stage.planned_end < today:
                delay_days = (today - stage.planned_end).days
                delays.append({
                    'stage': stage,
                    'delay_days': delay_days
                })
        
        return delays
    
    def update_status(self):
        """Aktualizuje status harmonogramu na podstawie etapów"""
        if not self.stages.count():
            self.status = 'draft'
            return
        
        # Sprawdź czy wszystkie etapy są ukończone
        if self.stages.filter(ProductionStage.status != 'completed').count() == 0:
            self.status = 'completed'
        # Sprawdź czy jakieś etapy są w trakcie
        elif self.stages.filter_by(status='in_progress').count() > 0:
            self.status = 'in_progress'
        # Sprawdź czy harmonogram jest potwierdzony
        elif self.status == 'draft' and self.stages.count() > 0:
            self.status = 'confirmed'
    
    def log_change(self, user_id, action, old_value=None, new_value=None, stage_id=None):
        """Zapisuje zmianę w historii"""
        history = ScheduleHistory(
            schedule_id=self.id,
            user_id=user_id,
            action=action,
            old_value=str(old_value) if old_value else None,
            new_value=str(new_value) if new_value else None,
            stage_id=stage_id
        )
        db.session.add(history)
    
    def create_stages(self):
        """Tworzy domyślne etapy produkcji na podstawie szablonów"""
        if not self.project.model_id:
            raise ValueError("Projekt musi mieć przypisany model")
        
        # Pobierz szablony dla modelu
        templates = ProductionTemplate.query.filter_by(model_id=self.project.model_id).all()
        
        if not templates:
            # Użyj domyślnych etapów
            default_stages = [
                ('tkanina', 'Przygotowanie tkaniny', 2),
                ('metal_ramki', 'Produkcja ramek metalowych', 3),
                ('pianka', 'Cięcie i formowanie pianki', 2),
                ('sklejka', 'Przygotowanie sklejki', 1),
                ('metal_montaz', 'Montaż elementów metalowych', 2),
                ('tapicerka', 'Tapicerowanie', 5)
            ]
            
            current_date = self.start_date
            for idx, (stage_name, _, duration) in enumerate(default_stages):
                end_date = self._add_working_days(current_date, duration - 1)
                
                stage = ProductionStage(
                    schedule_id=self.id,
                    stage_name=stage_name,
                    planned_start=current_date,
                    planned_end=end_date,
                    duration_days=duration,
                    order_index=idx
                )
                db.session.add(stage)
                
                current_date = self._add_working_days(end_date, 1)
            
            self.end_date = end_date
        else:
            # Użyj szablonów
            current_date = self.start_date
            for idx, template in enumerate(templates):
                # Oblicz czas trwania na podstawie ilości
                duration = int(template.setup_days + (template.days_per_unit * self.project.quantity))
                end_date = self._add_working_days(current_date, duration - 1)
                
                stage = ProductionStage(
                    schedule_id=self.id,
                    stage_name=template.stage_name,
                    planned_start=current_date,
                    planned_end=end_date,
                    duration_days=duration,
                    order_index=idx
                )
                db.session.add(stage)
                
                current_date = self._add_working_days(end_date, 1)
            
            self.end_date = end_date


class ProductionStage(db.Model):
    __tablename__ = 'production_stages'
    
    id = db.Column(db.Integer, primary_key=True)
    schedule_id = db.Column(db.Integer, db.ForeignKey('production_schedules.id'), nullable=False)
    stage_name = db.Column(db.String(100), nullable=False)
    planned_start = db.Column(db.Date, nullable=False)
    planned_end = db.Column(db.Date, nullable=False)
    actual_start = db.Column(db.Date)
    actual_end = db.Column(db.Date)
    duration_days = db.Column(db.Numeric(5, 2), nullable=False)
    dependency_stage_id = db.Column(db.Integer, db.ForeignKey('production_stages.id'))
    status = db.Column(db.String(50), default='pending')
    assigned_team = db.Column(db.String(100))
    notes = db.Column(db.Text)
    order_index = db.Column(db.Integer, default=0)
    
    # Relacje
    dependency = db.relationship('ProductionStage', remote_side=[id])
    
    def get_display_name(self):
        """Zwraca czytelną nazwę etapu"""
        stage_names = {
            'tkanina': 'Przygotowanie tkaniny',
            'metal_ramki': 'Produkcja ramek metalowych',
            'pianka': 'Cięcie i formowanie pianki',
            'sklejka': 'Przygotowanie sklejki',
            'metal_montaz': 'Montaż elementów metalowych',
            'tapicerka': 'Tapicerowanie',
            'cutting': 'Cięcie',
            'milling': 'Frezowanie',
            'assembly': 'Montaż',
            'upholstery': 'Tapicerowanie',
            'quality_control': 'Kontrola jakości',
            'packaging': 'Pakowanie'
        }
        return stage_names.get(self.stage_name, self.stage_name)
    
    def get_team_display(self):
        """Zwraca czytelną nazwę zespołu"""
        return self.assigned_team or 'Nieprzypisany'
    
    def get_progress_percentage(self):
        """Oblicza postęp etapu na podstawie dat"""
        if self.status == 'completed':
            return 100
        elif self.status == 'pending':
            return 0
        elif self.status == 'in_progress' and self.actual_start:
            today = datetime.now().date()
            total_days = (self.planned_end - self.planned_start).days
            elapsed_days = (today - self.actual_start).days
            if total_days > 0:
                percentage = min(100, int((elapsed_days / total_days) * 100))
                return max(0, percentage)
        return 0
    
    def can_start(self):
        """Sprawdza czy etap może być rozpoczęty"""
        if self.dependency:
            return self.dependency.status == 'completed'
        return True


class ProductionTemplate(db.Model):
    __tablename__ = 'production_templates'
    
    id = db.Column(db.Integer, primary_key=True)
    model_id = db.Column(db.Integer, db.ForeignKey('chair_models.id'), nullable=False)
    stage_name = db.Column(db.String(100), nullable=False)
    days_per_unit = db.Column(db.Numeric(5, 2), default=0.5)
    setup_days = db.Column(db.Numeric(5, 2), default=1.0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relacje
    model = db.relationship('ChairModel', backref='production_templates')
    
    @staticmethod
    def get_default_stages():
        """Zwraca domyślne etapy produkcji"""
        return [
            {'stage_name': 'tkanina', 'days_per_unit': 0.1, 'setup_days': 2},
            {'stage_name': 'metal_ramki', 'days_per_unit': 0.15, 'setup_days': 3},
            {'stage_name': 'pianka', 'days_per_unit': 0.1, 'setup_days': 2},
            {'stage_name': 'sklejka', 'days_per_unit': 0.05, 'setup_days': 1},
            {'stage_name': 'metal_montaz', 'days_per_unit': 0.1, 'setup_days': 2},
            {'stage_name': 'tapicerka', 'days_per_unit': 0.2, 'setup_days': 5}
        ]
    
    @classmethod
    def create_defaults_for_model(cls, model_id):
        """Tworzy domyślne szablony dla modelu"""
        templates = []
        for stage_data in cls.get_default_stages():
            template = cls(
                model_id=model_id,
                **stage_data
            )
            db.session.add(template)
            templates.append(template)
        
        db.session.commit()
        return templates


class TeamWorkload(db.Model):
    __tablename__ = 'team_workload'
    
    id = db.Column(db.Integer, primary_key=True)
    team_name = db.Column(db.String(100), nullable=False)
    date = db.Column(db.Date, nullable=False)
    allocated_hours = db.Column(db.Numeric(5, 2), default=0)
    capacity_hours = db.Column(db.Numeric(5, 2), default=8)
    
    __table_args__ = (
        db.UniqueConstraint('team_name', 'date', name='team_workload_unique'),
    )
    
    def get_utilization_percentage(self):
        """Oblicza procentowe wykorzystanie zespołu"""
        if self.capacity_hours == 0:
            return 0
        return min(100, int((float(self.allocated_hours) / float(self.capacity_hours)) * 100))
    
    @staticmethod
    def get_team_availability(team_name, date_param, hours_needed=None):
        """Sprawdza dostępność zespołu w danym dniu"""
        # Konwersja daty
        if hasattr(date_param, 'date'):
            # Jest to obiekt datetime
            date_param = date_param.date()
        
        workload = TeamWorkload.query.filter_by(
            team_name=team_name,
            date=date_param
        ).first()
        
        if workload:
            available_hours = float(workload.capacity_hours or 8) - float(workload.allocated_hours or 0)
            result = {
                'available_hours': available_hours,
                'capacity_hours': float(workload.capacity_hours or 8),
                'allocated_hours': float(workload.allocated_hours or 0),
                'utilization_percentage': workload.get_utilization_percentage(),
                'is_available': True
            }
            
            # Jeśli podano wymagane godziny, sprawdź czy zespół ma wystarczająco czasu
            if hours_needed is not None:
                try:
                    hours_needed_float = float(hours_needed)
                    result['is_available'] = available_hours >= hours_needed_float
                    result['hours_needed'] = hours_needed_float
                    result['hours_shortage'] = max(0, hours_needed_float - available_hours)
                except (TypeError, ValueError):
                    pass
                
        else:
            # Domyślna dostępność 8 godzin
            result = {
                'available_hours': 8.0,
                'capacity_hours': 8.0,
                'allocated_hours': 0.0,
                'utilization_percentage': 0,
                'is_available': True
            }
            
            if hours_needed is not None:
                try:
                    hours_needed_float = float(hours_needed)
                    result['is_available'] = 8.0 >= hours_needed_float
                    result['hours_needed'] = hours_needed_float
                    result['hours_shortage'] = max(0, hours_needed_float - 8.0)
                except (TypeError, ValueError):
                    pass
        
        return result


class ScheduleHistory(db.Model):
    __tablename__ = 'schedule_history'
    
    id = db.Column(db.Integer, primary_key=True)
    schedule_id = db.Column(db.Integer, db.ForeignKey('production_schedules.id'), nullable=False)
    stage_id = db.Column(db.Integer, db.ForeignKey('production_stages.id'))
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    action = db.Column(db.String(50), nullable=False)
    old_value = db.Column(db.Text)
    new_value = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relacje
    schedule = db.relationship('ProductionSchedule', backref='history')
    stage = db.relationship('ProductionStage')
    user = db.relationship('User')


class ProductionCalendar(db.Model):
    __tablename__ = 'production_calendar'
    
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, unique=True)
    is_working_day = db.Column(db.Boolean, default=True)
    capacity_percentage = db.Column(db.Integer, default=100)
    notes = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    @staticmethod
    def is_workday(date_param):
        """Sprawdza czy dany dzień jest dniem roboczym"""
        # Konwersja na date jeśli to datetime
        if hasattr(date_param, 'date'):
            date_param = date_param.date()
            
        # Sprawdź czy to weekend
        if date_param.weekday() >= 5:  # Sobota = 5, Niedziela = 6
            return False
        
        # Sprawdź czy to dzień wolny w kalendarzu
        calendar_entry = ProductionCalendar.query.filter_by(date=date_param).first()
        if calendar_entry:
            return calendar_entry.is_working_day
            
        return True
    
    @staticmethod
    def mark_holidays(year):
        """Oznacza święta w kalendarzu dla danego roku"""
        # Lista polskich świąt państwowych
        holidays = [
            date(year, 1, 1),    # Nowy Rok
            date(year, 1, 6),    # Trzech Króli
            date(year, 5, 1),    # Święto Pracy
            date(year, 5, 3),    # Święto Konstytucji 3 Maja
            date(year, 8, 15),   # Wniebowzięcie NMP
            date(year, 11, 1),   # Wszystkich Świętych
            date(year, 11, 11),  # Święto Niepodległości
            date(year, 12, 25),  # Boże Narodzenie
            date(year, 12, 26),  # Drugi dzień Bożego Narodzenia
        ]
        
        # Dodaj ruchome święta (Wielkanoc, Poniedziałek Wielkanocny, Boże Ciało)
        # Tu można dodać logikę obliczania dat ruchomych świąt
        
        for holiday_date in holidays:
            calendar_entry = ProductionCalendar.query.filter_by(date=holiday_date).first()
            if not calendar_entry:
                calendar_entry = ProductionCalendar(
                    date=holiday_date,
                    is_working_day=False,
                    capacity_percentage=0,
                    notes='Święto państwowe'
                )
                db.session.add(calendar_entry)
        
        db.session.commit()