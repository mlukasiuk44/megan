from app import db
from datetime import datetime, timedelta
from sqlalchemy import func, Index, CheckConstraint
from sqlalchemy.orm import validates
from sqlalchemy.dialects.postgresql import NUMERIC
import calendar

class ProductionTemplate(db.Model):
    __tablename__ = 'production_templates'
    
    id = db.Column(db.Integer, primary_key=True)
    model_id = db.Column(db.Integer, db.ForeignKey('chair_models.id', ondelete='CASCADE'))
    stage_name = db.Column(db.String(100), nullable=False)
    days_per_unit = db.Column(NUMERIC(5, 2), default=0.5)
    setup_days = db.Column(NUMERIC(5, 2), default=1.0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relacje
    model = db.relationship('ChairModel', backref='production_templates')
    
    __table_args__ = (
        Index('idx_production_templates_model_id', 'model_id'),
    )
    
    @staticmethod
    def get_default_stages():
        """Zwraca domyślne etapy produkcji z czasami"""
        return [
            {'name': 'tkanina', 'order': 1, 'days_per_unit': 0.5, 'setup_days': 1.0},
            {'name': 'metal_ramki', 'order': 2, 'days_per_unit': 0.3, 'setup_days': 2.0},
            {'name': 'pianka', 'order': 3, 'days_per_unit': 0.4, 'setup_days': 1.0},
            {'name': 'sklejka', 'order': 4, 'days_per_unit': 0.2, 'setup_days': 1.0},
            {'name': 'metal_montaz', 'order': 5, 'days_per_unit': 0.3, 'setup_days': 1.0},
            {'name': 'tapicerka', 'order': 6, 'days_per_unit': 1.0, 'setup_days': 2.0},
        ]
    
    @classmethod
    def create_defaults_for_model(cls, model_id):
        """Tworzy domyślne szablony dla modelu"""
        templates = []
        for stage in cls.get_default_stages():
            template = cls(
                model_id=model_id,
                stage_name=stage['name'],
                days_per_unit=stage['days_per_unit'],
                setup_days=stage['setup_days']
            )
            templates.append(template)
            db.session.add(template)
        
        db.session.commit()
        return templates

class ProductionSchedule(db.Model):
    __tablename__ = 'production_schedules'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id', ondelete='CASCADE'), 
                          nullable=False, unique=True)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(50), default='draft')
    created_by = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relacje
    project = db.relationship('Project', backref=db.backref('schedule', uselist=False))
    creator = db.relationship('User', foreign_keys=[created_by], backref='created_schedules')
    stages = db.relationship('ProductionStage', backref='schedule', cascade='all, delete-orphan',
                           order_by='ProductionStage.order_index')
    history = db.relationship('ScheduleHistory', backref='schedule', cascade='all, delete-orphan')
    
    __table_args__ = (
        Index('idx_production_schedules_status', 'status'),
        Index('idx_production_schedules_dates', 'start_date', 'end_date'),
        CheckConstraint("status IN ('draft', 'confirmed', 'in_progress', 'completed', 'cancelled')", 
                       name='production_schedules_status_check'),
    )
    
    STATUSES = ['draft', 'confirmed', 'in_progress', 'completed', 'cancelled']
    
    @validates('status')
    def validate_status(self, key, value):
        if value not in self.STATUSES:
            raise ValueError(f"Invalid status: {value}")
        return value
    
    def calculate_timeline(self):
        """Oblicza harmonogram na podstawie szablonów"""
        if not self.project.model_id:
            raise ValueError("Project must have a model assigned")
            
        templates = ProductionTemplate.query.filter_by(model_id=self.project.model_id).all()
        if not templates:
            templates = ProductionTemplate.create_defaults_for_model(self.project.model_id)
        
        current_date = self.start_date
        stages_data = []
        
        # Sortuj szablony według kolejności etapów
        sorted_templates = sorted(templates, key=lambda x: self._get_stage_order(x.stage_name))
        
        for i, template in enumerate(sorted_templates):
            # Oblicz czas trwania etapu
            # Uwzględnij różne ilości krzeseł
            total_quantity = self.project.quantity
            if hasattr(self.project, 'quantity_1person'):
                total_quantity = (self.project.quantity_1person + 
                                self.project.quantity_2person * 2 + 
                                self.project.quantity_straponteny)
            
            duration = float(template.setup_days) + (float(template.days_per_unit) * total_quantity)
            duration_days = max(1, int(duration))
            
            # Oblicz datę końcową z uwzględnieniem dni roboczych
            end_date = self._add_working_days(current_date, duration_days - 1)
            
            stages_data.append({
                'stage_name': template.stage_name,
                'planned_start': current_date,
                'planned_end': end_date,
                'duration_days': duration,
                'order_index': i
            })
            
            # Następny etap zaczyna się dzień po zakończeniu poprzedniego
            current_date = self._add_working_days(end_date, 1)
        
        self.end_date = stages_data[-1]['planned_end'] if stages_data else self.start_date
        return stages_data
    
    def create_stages(self):
        """Tworzy etapy produkcji na podstawie obliczonego harmonogramu"""
        stages_data = self.calculate_timeline()
        
        # Usuń stare etapy jeśli istnieją
        ProductionStage.query.filter_by(schedule_id=self.id).delete()
        
        # Dodaj nowe etapy
        for stage_data in stages_data:
            stage = ProductionStage(
                schedule_id=self.id,
                **stage_data
            )
            db.session.add(stage)
        
        # Aktualizuj daty w projekcie
        self.project.production_start_date = self.start_date
        self.project.production_end_date = self.end_date
        self.project.production_status = 'scheduled'
        
        db.session.commit()
        return self.stages
    
    def _add_working_days(self, start_date, days):
        """Dodaje dni robocze z uwzględnieniem kalendarza produkcyjnego"""
        if days == 0:
            return start_date
            
        current = start_date
        working_days_added = 0
        
        while working_days_added < days:
            current = current + timedelta(days=1)
            if self._is_working_day(current):
                working_days_added += 1
                
        return current
    
    def _is_working_day(self, date):
        """Sprawdza czy dzień jest roboczy"""
        # Sprawdź w kalendarzu produkcyjnym
        cal_day = ProductionCalendar.query.filter_by(date=date).first()
        if cal_day:
            return cal_day.is_working_day
            
        # Domyślnie: poniedziałek-piątek to dni robocze
        return date.weekday() < 5
    
    def _get_stage_order(self, stage_name):
        """Zwraca kolejność etapu"""
        stage_order = {
            'tkanina': 1,
            'metal_ramki': 2,
            'pianka': 3,
            'sklejka': 4,
            'metal_montaz': 5,
            'tapicerka': 6
        }
        return stage_order.get(stage_name, 99)
    
    def get_progress_percentage(self):
        """Oblicza procent ukończenia całego harmonogramu"""
        if not self.stages:
            return 0
            
        total_duration = sum(float(stage.duration_days) for stage in self.stages)
        completed_duration = sum(
            float(stage.duration_days) for stage in self.stages 
            if stage.status == 'completed'
        )
        
        if total_duration == 0:
            return 0
            
        return int((completed_duration / total_duration) * 100)
    
    def update_status(self):
        """Automatycznie aktualizuje status harmonogramu"""
        if all(stage.status == 'completed' for stage in self.stages):
            self.status = 'completed'
            self.project.production_status = 'completed'
        elif any(stage.status in ['in_progress', 'completed'] for stage in self.stages):
            self.status = 'in_progress'
            self.project.production_status = 'in_progress'
        elif all(stage.status == 'pending' for stage in self.stages):
            if self.status not in ['draft', 'confirmed']:
                self.status = 'confirmed'
    
    def check_delays(self):
        """Sprawdza opóźnienia w harmonogramie"""
        today = datetime.now().date()
        delays = []
        
        for stage in self.stages:
            if stage.status != 'completed' and stage.planned_end < today:
                days_delayed = (today - stage.planned_end).days
                delays.append({
                    'stage': stage,
                    'days_delayed': days_delayed
                })
                stage.status = 'delayed'
        
        return delays
    
    def log_change(self, user_id, action, old_value=None, new_value=None, stage_id=None):
        """Zapisuje zmianę w historii"""
        history = ScheduleHistory(
            schedule_id=self.id,
            stage_id=stage_id,
            user_id=user_id,
            action=action,
            old_value=str(old_value) if old_value else None,
            new_value=str(new_value) if new_value else None
        )
        db.session.add(history)

class ProductionStage(db.Model):
    __tablename__ = 'production_stages'
    
    id = db.Column(db.Integer, primary_key=True)
    schedule_id = db.Column(db.Integer, db.ForeignKey('production_schedules.id', ondelete='CASCADE'), 
                           nullable=False)
    stage_name = db.Column(db.String(100), nullable=False)
    planned_start = db.Column(db.Date, nullable=False)
    planned_end = db.Column(db.Date, nullable=False)
    actual_start = db.Column(db.Date)
    actual_end = db.Column(db.Date)
    duration_days = db.Column(NUMERIC(5, 2), nullable=False)
    dependency_stage_id = db.Column(db.Integer, db.ForeignKey('production_stages.id', ondelete='SET NULL'))
    status = db.Column(db.String(50), default='pending')
    assigned_team = db.Column(db.String(100))
    notes = db.Column(db.Text)
    order_index = db.Column(db.Integer, default=0)
    
    # Relacje
    dependency = db.relationship('ProductionStage', remote_side=[id], backref='dependent_stages')
    
    __table_args__ = (
        Index('idx_production_stages_schedule_id', 'schedule_id'),
        Index('idx_production_stages_status', 'status'),
        Index('idx_production_stages_dates', 'planned_start', 'planned_end'),
        CheckConstraint("status IN ('pending', 'in_progress', 'completed', 'delayed', 'on_hold')", 
                       name='production_stages_status_check'),
    )
    
    STATUSES = ['pending', 'in_progress', 'completed', 'delayed', 'on_hold']
    
    @validates('status')
    def validate_status(self, key, value):
        if value not in self.STATUSES:
            raise ValueError(f"Invalid status: {value}")
        
        # Automatycznie ustaw daty rzeczywiste przy zmianie statusu
        if value == 'in_progress' and not self.actual_start:
            self.actual_start = datetime.now().date()
        elif value == 'completed' and not self.actual_end:
            self.actual_end = datetime.now().date()
            
        return value
    
    def get_progress_percentage(self):
        """Oblicza procent ukończenia etapu"""
        if self.status == 'completed':
            return 100
        elif self.status == 'in_progress' and self.actual_start:
            today = datetime.now().date()
            total_days = (self.planned_end - self.planned_start).days + 1
            
            if total_days <= 0:
                return 0
                
            elapsed_days = (today - self.actual_start).days + 1
            progress = min(100, int((elapsed_days / total_days) * 100))
            return max(0, progress)
        
        return 0
    
    def get_display_name(self):
        """Zwraca czytelną nazwę etapu"""
        names = {
            'tkanina': 'Przygotowanie tkaniny',
            'metal_ramki': 'Produkcja ramek metalowych',
            'pianka': 'Cięcie i formowanie pianki',
            'sklejka': 'Przygotowanie sklejki',
            'metal_montaz': 'Montaż elementów metalowych',
            'tapicerka': 'Tapicerowanie'
        }
        return names.get(self.stage_name, self.stage_name)
    
    def get_team_display(self):
        """Zwraca czytelną nazwę zespołu"""
        teams = {
            'tkanina': 'Dział Tkanin',
            'metal_ramki': 'Spawalnia',
            'pianka': 'Dział Pianki',
            'sklejka': 'Stolarnia',
            'metal_montaz': 'Montaż',
            'tapicerka': 'Tapicernia'
        }
        return self.assigned_team or teams.get(self.stage_name, 'Nieprzypisany')
    
    def can_start(self):
        """Sprawdza czy etap może zostać rozpoczęty"""
        if self.dependency:
            return self.dependency.status == 'completed'
        return True
    
    def reschedule(self, new_start_date):
        """Przesuwa etap zachowując czas trwania"""
        duration = (self.planned_end - self.planned_start).days
        self.planned_start = new_start_date
        self.planned_end = new_start_date + timedelta(days=duration)
        
        # Przesuń wszystkie zależne etapy
        for dependent in self.dependent_stages:
            if dependent.planned_start < self.planned_end:
                days_to_shift = (self.planned_end - dependent.planned_start).days + 1
                dependent.reschedule(dependent.planned_start + timedelta(days=days_to_shift))

class ProductionCalendar(db.Model):
    __tablename__ = 'production_calendar'
    
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, unique=True)
    is_working_day = db.Column(db.Boolean, default=True)
    capacity_percentage = db.Column(db.Integer, default=100)
    notes = db.Column(db.String(255))
    
    __table_args__ = (
        Index('idx_production_calendar_date', 'date'),
        CheckConstraint('capacity_percentage >= 0 AND capacity_percentage <= 100', 
                       name='capacity_percentage_check'),
    )
    
    @classmethod
    def mark_holidays(cls, year):
        """Oznacza święta państwowe jako dni wolne"""
        # Lista stałych świąt w Polsce
        holidays = [
            (1, 1),   # Nowy Rok
            (1, 6),   # Trzech Króli
            (5, 1),   # Święto Pracy
            (5, 3),   # Święto Konstytucji 3 Maja
            (8, 15),  # Wniebowzięcie NMP
            (11, 1),  # Wszystkich Świętych
            (11, 11), # Święto Niepodległości
            (12, 25), # Boże Narodzenie
            (12, 26), # Drugi dzień Bożego Narodzenia
        ]
        
        for month, day in holidays:
            date = datetime(year, month, day).date()
            cal_day = cls.query.filter_by(date=date).first()
            if not cal_day:
                cal_day = cls(date=date)
                db.session.add(cal_day)
            
            cal_day.is_working_day = False
            cal_day.notes = 'Święto państwowe'
        
        db.session.commit()
    
    @classmethod
    def get_working_days_in_month(cls, year, month):
        """Zwraca liczbę dni roboczych w miesiącu"""
        start_date = datetime(year, month, 1).date()
        if month == 12:
            end_date = datetime(year + 1, 1, 1).date() - timedelta(days=1)
        else:
            end_date = datetime(year, month + 1, 1).date() - timedelta(days=1)
        
        working_days = 0
        current = start_date
        
        while current <= end_date:
            cal_day = cls.query.filter_by(date=current).first()
            if cal_day:
                if cal_day.is_working_day:
                    working_days += 1
            elif current.weekday() < 5:  # Pon-Pt
                working_days += 1
            
            current += timedelta(days=1)
        
        return working_days

class TeamWorkload(db.Model):
    __tablename__ = 'team_workload'
    
    id = db.Column(db.Integer, primary_key=True)
    team_name = db.Column(db.String(100), nullable=False)
    date = db.Column(db.Date, nullable=False)
    allocated_hours = db.Column(NUMERIC(5, 2), default=0)
    capacity_hours = db.Column(NUMERIC(5, 2), default=8)
    
    __table_args__ = (
        db.UniqueConstraint('team_name', 'date', name='team_workload_unique'),
        Index('idx_team_workload_date', 'date', 'team_name'),
        CheckConstraint('allocated_hours >= 0 AND capacity_hours > 0', 
                       name='team_workload_hours_check'),
    )
    
    @classmethod
    def get_team_availability(cls, team_name, start_date, end_date):
        """Zwraca dostępność zespołu w danym okresie"""
        workload = cls.query.filter(
            cls.team_name == team_name,
            cls.date >= start_date,
            cls.date <= end_date
        ).all()
        
        availability = {}
        current = start_date
        
        while current <= end_date:
            day_workload = next((w for w in workload if w.date == current), None)
            if day_workload:
                available_hours = float(day_workload.capacity_hours) - float(day_workload.allocated_hours)
                availability[current] = {
                    'allocated': float(day_workload.allocated_hours),
                    'capacity': float(day_workload.capacity_hours),
                    'available': available_hours,
                    'utilization': (float(day_workload.allocated_hours) / float(day_workload.capacity_hours)) * 100
                }
            else:
                availability[current] = {
                    'allocated': 0,
                    'capacity': 8,
                    'available': 8,
                    'utilization': 0
                }
            
            current += timedelta(days=1)
        
        return availability
    
    @classmethod
    def allocate_hours(cls, team_name, date, hours):
        """Alokuje godziny dla zespołu"""
        workload = cls.query.filter_by(team_name=team_name, date=date).first()
        if not workload:
            workload = cls(team_name=team_name, date=date, allocated_hours=0)
            db.session.add(workload)
        
        workload.allocated_hours = float(workload.allocated_hours) + hours
        db.session.commit()
        
        return workload

class ScheduleHistory(db.Model):
    __tablename__ = 'schedule_history'
    
    id = db.Column(db.Integer, primary_key=True)
    schedule_id = db.Column(db.Integer, db.ForeignKey('production_schedules.id', ondelete='CASCADE'), 
                           nullable=False)
    stage_id = db.Column(db.Integer, db.ForeignKey('production_stages.id', ondelete='CASCADE'))
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'))
    action = db.Column(db.String(50), nullable=False)
    old_value = db.Column(db.Text)
    new_value = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relacje
    stage = db.relationship('ProductionStage')
    user = db.relationship('User')
    
    __table_args__ = (
        Index('idx_schedule_history_schedule_id', 'schedule_id'),
        Index('idx_schedule_history_created_at', 'created_at'),
    )