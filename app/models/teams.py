# ============================================
# models/teams.py - Wykorzystanie istniejących tabel assembly_teams
# ============================================

from app import db
from datetime import datetime

class AssemblyTeam(db.Model):
    """Model ekipy montażowej - wykorzystuje istniejącą tabelę"""
    __tablename__ = 'assembly_teams'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    leader_name = db.Column(db.String(100))
    leader_phone = db.Column(db.String(20))
    leader_email = db.Column(db.String(100))
    team_size = db.Column(db.Integer, default=2)
    specialization = db.Column(db.String(100))
    vehicle_registration = db.Column(db.String(20))
    vehicle_type = db.Column(db.String(50))
    is_active = db.Column(db.Boolean, default=True)
    max_projects_per_month = db.Column(db.Integer, default=10)
    daily_rate = db.Column(db.Numeric(10, 2))
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relacje
    assignments = db.relationship('AssemblyAssignment', backref='team', lazy='dynamic')
    availability = db.relationship('AssemblyTeamAvailability', backref='team', lazy='dynamic')
    
    def __repr__(self):
        return f'<Ekipa {self.name}>'


class AssemblyAssignment(db.Model):
    """Przypisanie ekipy do projektu - wykorzystuje istniejącą tabelę"""
    __tablename__ = 'assembly_assignments'
    
    id = db.Column(db.Integer, primary_key=True)
    team_id = db.Column(db.Integer, db.ForeignKey('assembly_teams.id'), nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    location = db.Column(db.String(200))
    contact_person = db.Column(db.String(100))
    contact_phone = db.Column(db.String(20))
    status = db.Column(db.String(50), default='planned')
    estimated_cost = db.Column(db.Numeric(10, 2))
    actual_cost = db.Column(db.Numeric(10, 2))
    travel_distance_km = db.Column(db.Integer)
    accommodation_required = db.Column(db.Boolean, default=False)
    notes = db.Column(db.Text)
    assembly_protocol_path = db.Column(db.String(255))
    photos_path = db.Column(db.String(255))
    actual_start_date = db.Column(db.Date)
    actual_end_date = db.Column(db.Date)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    confirmed_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    
    # Relacje
    project = db.relationship('Project', backref='assembly_assignments')
    creator = db.relationship('User', foreign_keys=[created_by])
    
    def __repr__(self):
        return f'<Przypisanie Ekipa:{self.team_id} Projekt:{self.project_id}>'


class AssemblyTeamAvailability(db.Model):
    """Dostępność ekipy - wykorzystuje istniejącą tabelę"""
    __tablename__ = 'assembly_team_availability'
    
    id = db.Column(db.Integer, primary_key=True)
    team_id = db.Column(db.Integer, db.ForeignKey('assembly_teams.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    is_available = db.Column(db.Boolean, default=True)
    reason = db.Column(db.String(100))
    
    __table_args__ = (
        db.UniqueConstraint('team_id', 'date', name='_team_date_uc'),
    )


# ============================================
# forms/teams.py - Formularze
# ============================================

from flask_wtf import FlaskForm
from wtforms import StringField, IntegerField, SelectField, DateField, TextAreaField, DecimalField, SubmitField, BooleanField
from wtforms.validators import DataRequired, Length, Optional, Email, NumberRange

class TeamForm(FlaskForm):
    """Formularz tworzenia/edycji ekipy"""
    name = StringField('Nazwa ekipy', validators=[
        DataRequired(message='Nazwa jest wymagana'),
        Length(min=3, max=100, message='Nazwa musi mieć od 3 do 100 znaków')
    ])
    
    leader_name = StringField('Kierownik ekipy', validators=[
        Optional(),
        Length(max=100)
    ])
    
    leader_phone = StringField('Telefon kierownika', validators=[
        Optional(),
        Length(max=20)
    ])
    
    leader_email = StringField('Email kierownika', validators=[
        Optional(),
        Email(message='Nieprawidłowy adres email')
    ])
    
    team_size = IntegerField('Liczba członków', validators=[
        DataRequired(),
        NumberRange(min=1, max=20)
    ], default=2)
    
    specialization = SelectField('Specjalizacja', choices=[
        ('', '-- Wybierz --'),
        ('montaż kinowy', 'Montaż kinowy'),
        ('sale koncertowe', 'Sale koncertowe'),
        ('obiekty sportowe', 'Obiekty sportowe'),
        ('uniwersalna', 'Uniwersalna')
    ])
    
    vehicle_type = SelectField('Typ pojazdu', choices=[
        ('', '-- Wybierz --'),
        ('osobowy', 'Osobowy'),
        ('bus', 'Bus'),
        ('dostawczy', 'Dostawczy'),
        ('ciężarowy', 'Ciężarowy')
    ])
    
    vehicle_registration = StringField('Nr rejestracyjny', validators=[
        Optional(),
        Length(max=20)
    ])
    
    daily_rate = DecimalField('Stawka dzienna (PLN)', validators=[
        Optional(),
        NumberRange(min=0)
    ], places=2)
    
    notes = TextAreaField('Uwagi', validators=[
        Optional(),
        Length(max=1000)
    ])
    
    submit = SubmitField('Zapisz ekipę')


class AssignmentForm(FlaskForm):
    """Formularz przypisania ekipy do projektu"""
    team_id = SelectField('Ekipa', coerce=int, validators=[DataRequired()])
    start_date = DateField('Data rozpoczęcia', validators=[DataRequired()])
    end_date = DateField('Data zakończenia', validators=[DataRequired()])
    location = StringField('Lokalizacja', validators=[
        Optional(),
        Length(max=200)
    ])
    contact_person = StringField('Osoba kontaktowa', validators=[
        Optional(),
        Length(max=100)
    ])
    contact_phone = StringField('Telefon kontaktowy', validators=[
        Optional(),
        Length(max=20)
    ])
    travel_distance_km = IntegerField('Odległość (km)', validators=[
        Optional(),
        NumberRange(min=0)
    ])
    accommodation_required = BooleanField('Nocleg wymagany')
    estimated_cost = DecimalField('Szacowany koszt (PLN)', validators=[
        Optional(),
        NumberRange(min=0)
    ], places=2)
    notes = TextAreaField('Uwagi', validators=[Optional()])
    submit = SubmitField('Przypisz ekipę')


# ============================================
# routes/teams.py - Routing i logika
# ============================================

from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from datetime import datetime, timedelta, date
import calendar
from sqlalchemy import and_, or_

from .. import db
from ..models.teams import AssemblyTeam, AssemblyAssignment, AssemblyTeamAvailability
from ..models import Project
from ..forms.teams import TeamForm, AssignmentForm

teams_bp = Blueprint('teams', __name__, url_prefix='/admin/timeline')


@teams_bp.route('/workload')
@login_required
def workload():
    """Kalendarz obciążenia zespołów - główny widok"""
    # Pobierz miesiąc i rok
    year = request.args.get('year', datetime.now().year, type=int)
    month = request.args.get('month', datetime.now().month, type=int)
    
    # Walidacja
    if month < 1:
        month = 12
        year -= 1
    elif month > 12:
        month = 1
        year += 1
    
    # Przygotuj kalendarz
    cal = calendar.monthcalendar(year, month)
    
    # Pobierz wszystkie aktywne ekipy
    teams = AssemblyTeam.query.filter_by(is_active=True).order_by(AssemblyTeam.name).all()
    
    # Pobierz przypisania dla tego miesiąca
    start_date = date(year, month, 1)
    if month == 12:
        end_date = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        end_date = date(year, month + 1, 1) - timedelta(days=1)
    
    assignments = AssemblyAssignment.query.filter(
        or_(
            and_(AssemblyAssignment.start_date >= start_date, 
                 AssemblyAssignment.start_date <= end_date),
            and_(AssemblyAssignment.end_date >= start_date, 
                 AssemblyAssignment.end_date <= end_date),
            and_(AssemblyAssignment.start_date < start_date, 
                 AssemblyAssignment.end_date > end_date)
        )
    ).all()
    
    # Kolory dla ekip
    team_colors = [
        '#3498db', '#e74c3c', '#2ecc71', '#f39c12', 
        '#9b59b6', '#1abc9c', '#34495e', '#e67e22',
        '#16a085', '#27ae60', '#2980b9', '#8e44ad'
    ]
    
    # Przypisz kolory do ekip
    team_color_map = {}
    for i, team in enumerate(teams):
        team_color_map[team.id] = team_colors[i % len(team_colors)]
    
    # Przygotuj dane kalendarza
    calendar_data = []
    for week in cal:
        week_data = []
        for day in week:
            if day == 0:
                week_data.append(None)
            else:
                current_date = date(year, month, day)
                
                # Znajdź przypisania dla tego dnia
                day_assignments = []
                for assignment in assignments:
                    if assignment.start_date <= current_date <= assignment.end_date:
                        day_assignments.append({
                            'team': assignment.team.name,
                            'team_color': team_color_map.get(assignment.team_id, '#95a5a6'),
                            'project': assignment.project.name if assignment.project else 'Projekt',
                            'project_id': assignment.project_id,
                            'status': assignment.status,
                            'location': assignment.location
                        })
                
                week_data.append({
                    'day': day,
                    'date': current_date,
                    'assignments': day_assignments,
                    'is_today': current_date == date.today(),
                    'is_weekend': current_date.weekday() >= 5
                })
        calendar_data.append(week_data)
    
    # Nawigacja
    prev_month = month - 1
    prev_year = year
    if prev_month < 1:
        prev_month = 12
        prev_year -= 1
    
    next_month = month + 1
    next_year = year
    if next_month > 12:
        next_month = 1
        next_year += 1
    
    # Przypisz kolory do obiektów team dla legendy
    for team in teams:
        team.color = team_color_map.get(team.id, '#95a5a6')
    
    return render_template('admin/timeline/workload.html',
                         teams=teams,
                         calendar_data=calendar_data,
                         year=year,
                         month=month,
                         month_name=calendar.month_name[month],
                         prev_year=prev_year,
                         prev_month=prev_month,
                         next_year=next_year,
                         next_month=next_month)


@teams_bp.route('/teams')
@login_required
def manage_teams():
    """Zarządzanie ekipami"""
    teams = AssemblyTeam.query.filter_by(is_active=True).order_by(AssemblyTeam.name).all()
    return render_template('admin/timeline/teams_manage.html', teams=teams)


@teams_bp.route('/teams/create', methods=['GET', 'POST'])
@login_required
def create_team():
    """Tworzenie nowej ekipy"""
    form = TeamForm()
    
    if form.validate_on_submit():
        team = AssemblyTeam(
            name=form.name.data,
            leader_name=form.leader_name.data,
            leader_phone=form.leader_phone.data,
            leader_email=form.leader_email.data,
            team_size=form.team_size.data,
            specialization=form.specialization.data,
            vehicle_type=form.vehicle_type.data,
            vehicle_registration=form.vehicle_registration.data,
            daily_rate=form.daily_rate.data,
            notes=form.notes.data
        )
        db.session.add(team)
        db.session.commit()
        flash(f'Ekipa {team.name} została utworzona.', 'success')
        return redirect(url_for('teams.manage_teams'))
    
    return render_template('admin/timeline/team_create.html', form=form)


@teams_bp.route('/teams/<int:team_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_team(team_id):
    """Edycja ekipy"""
    team = AssemblyTeam.query.get_or_404(team_id)
    form = TeamForm(obj=team)
    
    if form.validate_on_submit():
        team.name = form.name.data
        team.leader_name = form.leader_name.data
        team.leader_phone = form.leader_phone.data
        team.leader_email = form.leader_email.data
        team.team_size = form.team_size.data
        team.specialization = form.specialization.data
        team.vehicle_type = form.vehicle_type.data
        team.vehicle_registration = form.vehicle_registration.data
        team.daily_rate = form.daily_rate.data
        team.notes = form.notes.data
        team.updated_at = datetime.utcnow()
        
        db.session.commit()
        flash(f'Ekipa {team.name} została zaktualizowana.', 'success')
        return redirect(url_for('teams.manage_teams'))
    
    return render_template('admin/timeline/team_edit.html', form=form, team=team)


@teams_bp.route('/teams/<int:team_id>/delete', methods=['POST'])
@login_required
def delete_team(team_id):
    """Usuwanie ekipy (soft delete)"""
    team = AssemblyTeam.query.get_or_404(team_id)
    team.is_active = False
    db.session.commit()
    flash(f'Ekipa {team.name} została usunięta.', 'success')
    return redirect(url_for('teams.manage_teams'))


@teams_bp.route('/project/<int:project_id>/assign_team', methods=['GET', 'POST'])
@login_required
def assign_team(project_id):
    """Przypisanie ekipy do projektu"""
    project = Project.query.get_or_404(project_id)
    form = AssignmentForm()
    
    # Wypełnij listę ekip
    teams = AssemblyTeam.query.filter_by(is_active=True).order_by(AssemblyTeam.name).all()
    form.team_id.choices = [(t.id, t.name) for t in teams]
    
    if form.validate_on_submit():
        assignment = AssemblyAssignment(
            team_id=form.team_id.data,
            project_id=project_id,
            start_date=form.start_date.data,
            end_date=form.end_date.data,
            location=form.location.data,
            contact_person=form.contact_person.data,
            contact_phone=form.contact_phone.data,
            travel_distance_km=form.travel_distance_km.data,
            accommodation_required=form.accommodation_required.data,
            estimated_cost=form.estimated_cost.data,
            notes=form.notes.data,
            status='planned',
            created_by=current_user.id
        )
        db.session.add(assignment)
        db.session.commit()
        
        flash('Ekipa została przypisana do projektu.', 'success')
        return redirect(url_for('project.details', id=project_id))
    
    # Ustaw domyślne wartości
    if not form.start_date.data:
        form.start_date.data = date.today() + timedelta(days=7)
    if not form.end_date.data:
        form.end_date.data = form.start_date.data + timedelta(days=project.assembly_required_days or 1)
    
    return render_template('admin/timeline/assign_team.html', 
                         form=form, 
                         project=project)