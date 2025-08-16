# routes/timeline.py

from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, send_file
from flask_login import login_required, current_user
from datetime import datetime, timedelta
import calendar
from sqlalchemy import func, and_, or_
from functools import wraps
import io
import xlsxwriter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from sqlalchemy.orm import joinedload

from .. import db
from ..models import (User, Project, ChairModel, Notification, 
                     ProductionSchedule, ProductionStage, ProductionTemplate,
                     ProductionCalendar, TeamWorkload, ScheduleHistory, Role)

timeline_bp = Blueprint('timeline', __name__, url_prefix='/admin/timeline')

def admin_required(f):
    """Wymaga uprawnień administratora"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_administrator():
            flash('Musisz być administratorem, aby uzyskać dostęp do tej strony.', 'danger')
            return redirect(url_for('admin.dashboard'))
        return f(*args, **kwargs)
    return decorated_function

def production_permission_required(f):
    """Wymaga uprawnień do zarządzania produkcją"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for('auth.login'))
        
        # Admin ma zawsze dostęp
        if current_user.is_administrator():
            return f(*args, **kwargs)
        
        # Sprawdź uprawnienia roli
        if hasattr(current_user, 'role') and current_user.role:
            if (current_user.role.can_manage_production or 
                current_user.role.can_view_all_projects):
                return f(*args, **kwargs)
        
        flash('Nie masz uprawnień do zarządzania produkcją.', 'danger')
        return redirect(url_for('project.list'))
    return decorated_function

@timeline_bp.route('/')
@timeline_bp.route('/dashboard')
@login_required
@production_permission_required
def dashboard():
    """Dashboard planowania terminów"""
    # Pobierz projekty bez harmonogramu
    projects_without_schedule = Project.query.filter(
        ~Project.id.in_(db.session.query(ProductionSchedule.project_id))
    ).filter(
        Project.status.in_(['approved', 'in_production'])
    ).order_by(Project.deadline).all()
    
    # Pobierz aktywne harmonogramy
    active_schedules = ProductionSchedule.query.filter(
    ProductionSchedule.status.in_(['confirmed', 'in_progress'])
).order_by(ProductionSchedule.start_date).all()
    
    # Sprawdź opóźnienia
    delayed_schedules = []
    for schedule in active_schedules:
        delays = schedule.check_delays()
        if delays:
            delayed_schedules.append({
                'schedule': schedule,
                'delays': delays
            })
    
    # Statystyki
    today = datetime.now().date()
    stats = {
        'total_active': len(active_schedules),
        'in_progress': sum(1 for s in active_schedules if s.status == 'in_progress'),
        'delayed': len(delayed_schedules),
        'upcoming': sum(1 for s in active_schedules if s.start_date > today),
        'completed_this_month': ProductionSchedule.query.filter(
            ProductionSchedule.status == 'completed',
            func.extract('month', ProductionSchedule.end_date) == datetime.now().month,
            func.extract('year', ProductionSchedule.end_date) == datetime.now().year
        ).count()
    }
    
    return render_template('admin/timeline/dashboard.html',
                         projects_without_schedule=projects_without_schedule,
                     active_schedules=active_schedules,
                     delayed_schedules=delayed_schedules,
                     stats=stats,
                     today=datetime.now().date(),
                     datetime=datetime)

@timeline_bp.route('/calendar')
@login_required
@production_permission_required
def calendar_view():
    """Widok kalendarza"""
    year = request.args.get('year', datetime.now().year, type=int)
    month = request.args.get('month', datetime.now().month, type=int)
    
    # Walidacja
    if month < 1:
        month = 12
        year -= 1
    elif month > 12:
        month = 1
        year += 1
    
    # Pobierz harmonogramy dla danego miesiąca
    start_date = datetime(year, month, 1).date()
    if month == 12:
        end_date = datetime(year + 1, 1, 1).date() - timedelta(days=1)
    else:
        end_date = datetime(year, month + 1, 1).date() - timedelta(days=1)
    
    # Pobierz etapy w danym miesiącu
    stages = ProductionStage.query.join(ProductionSchedule).filter(
        or_(
            and_(ProductionStage.planned_start >= start_date, 
                 ProductionStage.planned_start <= end_date),
            and_(ProductionStage.planned_end >= start_date, 
                 ProductionStage.planned_end <= end_date),
            and_(ProductionStage.planned_start < start_date, 
                 ProductionStage.planned_end > end_date)
        ),
        ProductionSchedule.status.in_(['confirmed', 'in_progress'])
    ).all()
    
    # Przygotuj dane kalendarza
    cal = calendar.monthcalendar(year, month)
    calendar_data = []
    
    for week in cal:
        week_data = []
        for day in week:
            if day == 0:
                week_data.append(None)
            else:
                date = datetime(year, month, day).date()
                
                # Znajdź etapy w tym dniu
                day_stages = []
                for stage in stages:
                    if stage.planned_start <= date <= stage.planned_end:
                        # Safely get project_code
                        project_code = getattr(stage.schedule.project, 'project_code', None) or f'P{stage.schedule.project.id:04d}'
                        
                        day_stages.append({
                            'id': stage.id,
                            'project': stage.schedule.project.name,
                            'project_code': project_code,
                            'stage': stage.get_display_name(),
                            'status': stage.status,
                            'team': stage.get_team_display(),
                            'color': _get_stage_color(stage.stage_name)  # Add color for visual distinction
                        })
                
                # Sprawdź czy to dzień roboczy
                cal_day = ProductionCalendar.query.filter_by(date=date).first()
                is_working = cal_day.is_working_day if cal_day else (date.weekday() < 5)
                
                week_data.append({
                    'day': day,
                    'date': date,
                    'stages': day_stages,
                    'is_working': is_working,
                    'is_today': date == datetime.now().date(),
                    'notes': cal_day.notes if cal_day else None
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
    
    # Get all active schedules for the legend
    active_schedules = ProductionSchedule.query.filter(
        ProductionSchedule.status.in_(['confirmed', 'in_progress']),
        or_(
            and_(ProductionSchedule.start_date >= start_date, 
                 ProductionSchedule.start_date <= end_date),
            and_(ProductionSchedule.end_date >= start_date, 
                 ProductionSchedule.end_date <= end_date),
            and_(ProductionSchedule.start_date < start_date, 
                 ProductionSchedule.end_date > end_date)
        )
    ).all()
    
    # Prepare schedule list for legend
    schedules_list = []
    for schedule in active_schedules:
        project_code = getattr(schedule.project, 'project_code', None) or f'P{schedule.project.id:04d}'
        schedules_list.append({
            'id': schedule.id,
            'project_name': schedule.project.name,
            'project_code': project_code,
            'start_date': schedule.start_date,
            'end_date': schedule.end_date,
            'status': schedule.status
        })
    
    return render_template('admin/timeline/calendar.html',
                         year=year,
                         month=month,
                         month_name=calendar.month_name[month],
                         calendar_data=calendar_data,
                         prev_year=prev_year,
                         prev_month=prev_month,
                         next_year=next_year,
                         next_month=next_month,
                         schedules_list=schedules_list)

@timeline_bp.route('/gantt')
@login_required
@production_permission_required
def gantt_view():
    """Widok wykresu Gantta"""
    # Pobierz zakres dat
    start_date_str = request.args.get('start_date')
    end_date_str = request.args.get('end_date')
    
    if start_date_str:
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
    else:
        start_date = datetime.now().date()
    
    if end_date_str:
        end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
    else:
        end_date = start_date + timedelta(days=90)
    
    # Filtruj według statusu
    status_filter = request.args.get('status', 'active')
    if status_filter == 'active':
        status_list = ['confirmed', 'in_progress']
    elif status_filter == 'all':
        status_list = ProductionSchedule.STATUSES
    else:
        status_list = [status_filter]
    
    # Pobierz harmonogramy
    schedules = ProductionSchedule.query.filter(
    ProductionSchedule.status.in_(status_list),
    or_(
        and_(ProductionSchedule.start_date >= start_date, 
             ProductionSchedule.start_date <= end_date),
        and_(ProductionSchedule.end_date >= start_date, 
             ProductionSchedule.end_date <= end_date)
    )
).order_by(ProductionSchedule.start_date).all()
    
    # Przygotuj dane dla wykresu Gantta
    gantt_data = []
    for schedule in schedules:
        # Safely get project_code - use project_value or generate from ID
        project_code = getattr(schedule.project, 'project_code', None)
        if not project_code:
            project_code = getattr(schedule.project, 'project_value', None)
        if not project_code:
            project_code = f'P{schedule.project.id:04d}'
            
        project_name = f"{project_code} - {schedule.project.name}"
        
        for stage in schedule.stages:
            gantt_data.append({
                'id': f"{schedule.id}_{stage.id}",
                'project': project_name,
                'stage': stage.get_display_name(),
                'team': stage.get_team_display(),
                'start': stage.planned_start.isoformat(),
                'end': stage.planned_end.isoformat(),
                'progress': stage.get_progress_percentage(),
                'status': stage.status,
                'color': _get_status_color(stage.status)
            })
    
    return render_template('admin/timeline/gantt.html',
                         gantt_data=gantt_data,
                         start_date=start_date,
                         end_date=end_date,
                         status_filter=status_filter)

# In routes/timeline.py, the project_schedule function should look like this:

@timeline_bp.route('/project/<int:project_id>/schedule', methods=['GET', 'POST'])
@login_required
@admin_required
def project_schedule(project_id):
    """Harmonogram dla projektu"""
    project = Project.query.get_or_404(project_id)
    schedule = ProductionSchedule.query.filter_by(project_id=project_id).first()
    
    if request.method == 'POST':
        try:
            # Get start date first
            start_date_str = request.form.get('start_date')
            if not start_date_str:
                raise ValueError("Data rozpoczęcia jest wymagana")
            
            start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
            
            # Check if model is assigned
            if not project.model_id:
                model_id = request.form.get('model_id')
                if model_id:
                    project.model_id = model_id
                else:
                    raise ValueError("Projekt musi mieć przypisany model")
            
            # Create schedule if it doesn't exist
            if not schedule:
                # Set a temporary end_date (will be updated after stages are created)
                schedule = ProductionSchedule(
                    project_id=project_id,
                    start_date=start_date,
                    end_date=start_date,  # Temporary end_date
                    created_by=current_user.id,
                    status='draft'
                )
                db.session.add(schedule)
                db.session.flush()
            else:
                # Update existing schedule
                schedule.start_date = start_date
            
            # Get manually entered times for stages
            stages_data = []
            current_date = schedule.start_date
            
            # Iterate through 6 stages (0-5)
            for i in range(6):
                stage_name = request.form.get(f'stage_name_{i}')
                stage_days = request.form.get(f'stage_days_{i}')
                stage_notes = request.form.get(f'stage_notes_{i}', '')
                
                if stage_name and stage_days:
                    duration = float(stage_days)
                    duration_days = max(1, int(duration))
                    
                    # Calculate end date considering working days
                    end_date = schedule._add_working_days(current_date, duration_days - 1)
                    
                    stages_data.append({
                        'stage_name': stage_name,
                        'planned_start': current_date,
                        'planned_end': end_date,
                        'duration_days': duration,
                        'order_index': i,
                        'notes': stage_notes
                    })
                    
                    # Next stage starts the day after the previous one ends
                    current_date = schedule._add_working_days(end_date, 1)
            
            # Set schedule end date
            if stages_data:
                schedule.end_date = stages_data[-1]['planned_end']
            else:
                # If no stages, end date is the same as start date
                schedule.end_date = schedule.start_date
            
            # Delete old stages if they exist
            ProductionStage.query.filter_by(schedule_id=schedule.id).delete()
            
            # Add new stages
            for stage_data in stages_data:
                stage = ProductionStage(
                    schedule_id=schedule.id,
                    **stage_data
                )
                db.session.add(stage)
            
            # Set status
            schedule.status = 'confirmed'
            
            # Save in history
            schedule.log_change(current_user.id, 'created', 
                              new_value=f"Harmonogram utworzony z datą rozpoczęcia {schedule.start_date}")
            
            db.session.commit()
            flash('Harmonogram został utworzony pomyślnie', 'success')
            
            # Send notifications
            _send_schedule_notifications(schedule)
            
            return redirect(url_for('timeline.project_schedule', project_id=project_id))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Błąd podczas tworzenia harmonogramu: {str(e)}', 'danger')
    
    # Get available models if project doesn't have one assigned
    models = None
    if not project.model_id:
        models = ChairModel.query.order_by(ChairModel.name).all()
    
    # Get time templates if model is assigned
    templates = None
    if project.model_id:
        templates = ProductionTemplate.query.filter_by(model_id=project.model_id).all()
        if not templates:
            # Create default templates if they don't exist
            default_stages = [
                ('tkanina', 2, 1),
                ('metal_ramki', 3, 1),
                ('pianka', 2, 1),
                ('sklejka', 1, 0.5),
                ('metal_montaz', 2, 1),
                ('tapicerka', 5, 2)
            ]
            
            for stage_name, days, setup in default_stages:
                template = ProductionTemplate(
                    model_id=project.model_id,
                    stage_name=stage_name,
                    days_per_unit=0.1,  # Default time per unit
                    setup_days=setup
                )
                db.session.add(template)
            
            try:
                db.session.commit()
                templates = ProductionTemplate.query.filter_by(model_id=project.model_id).all()
            except:
                db.session.rollback()
                templates = []
    
    # Get change history
    history = []
    if schedule:
        history = ScheduleHistory.query.filter_by(schedule_id=schedule.id)\
                                     .order_by(ScheduleHistory.created_at.desc())\
                                     .limit(20).all()
    
    return render_template('admin/timeline/project_schedule.html',
                         project=project,
                         schedule=schedule,
                         models=models,
                         templates=templates,
                         history=history,
                         today=datetime.now().date())

@timeline_bp.route('/stage/<int:stage_id>/update', methods=['POST'])
@login_required
@admin_required
def update_stage(stage_id):
    """Aktualizuje etap produkcji"""
    stage = ProductionStage.query.get_or_404(stage_id)
    
    try:
        data = request.get_json()
        changes = []
        
        # Aktualizuj daty
        if 'planned_start' in data:
            old_start = stage.planned_start
            new_start = datetime.strptime(data['planned_start'], '%Y-%m-%d').date()
            duration = (stage.planned_end - stage.planned_start).days
            stage.planned_start = new_start
            stage.planned_end = new_start + timedelta(days=duration)
            changes.append(('planned_start', old_start, new_start))
        
        if 'planned_end' in data:
            old_end = stage.planned_end
            stage.planned_end = datetime.strptime(data['planned_end'], '%Y-%m-%d').date()
            stage.duration_days = (stage.planned_end - stage.planned_start).days + 1
            changes.append(('planned_end', old_end, stage.planned_end))
        
        # Aktualizuj status
        if 'status' in data:
            old_status = stage.status
            stage.status = data['status']
            changes.append(('status', old_status, stage.status))
        
        # Aktualizuj zespół
        if 'assigned_team' in data:
            old_team = stage.assigned_team
            stage.assigned_team = data['assigned_team']
            changes.append(('assigned_team', old_team, stage.assigned_team))
        
        # Aktualizuj notatki
        if 'notes' in data:
            old_notes = stage.notes
            stage.notes = data['notes']
            changes.append(('notes', old_notes[:50] if old_notes else None, 
                          stage.notes[:50] if stage.notes else None))
        
        # Zapisz zmiany w historii
        for field, old_val, new_val in changes:
            stage.schedule.log_change(current_user.id, f'updated_{field}', 
                                    old_value=old_val, new_value=new_val, 
                                    stage_id=stage.id)
        
        # Aktualizuj status harmonogramu
        stage.schedule.update_status()
        stage.schedule.updated_at = datetime.utcnow()
        
        # Aktualizuj daty w projekcie
        if hasattr(stage.schedule.project, 'production_start_date'):
            stage.schedule.project.production_start_date = stage.schedule.start_date
            stage.schedule.project.production_end_date = stage.schedule.end_date
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Etap zaktualizowany pomyślnie',
            'progress': stage.get_progress_percentage()
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 400

@timeline_bp.route('/templates')
@login_required
@admin_required
def templates_list():
    """Lista szablonów czasów produkcji"""
    models = ChairModel.query.order_by(ChairModel.name).all()
    
    # Pobierz szablony dla każdego modelu
    models_with_templates = []
    for model in models:
        templates = ProductionTemplate.query.filter_by(model_id=model.id).all()
        models_with_templates.append({
            'model': model,
            'templates': templates,
            'has_templates': len(templates) > 0
        })
    
    return render_template('admin/timeline/templates_list.html',
                         models_with_templates=models_with_templates)

@timeline_bp.route('/templates/model/<int:model_id>')
@login_required
@admin_required
def model_templates(model_id):
    """Zarządzanie szablonami czasów dla modelu"""
    model = ChairModel.query.get_or_404(model_id)
    templates = ProductionTemplate.query.filter_by(model_id=model_id).all()
    
    if not templates:
        # Utwórz domyślne szablony
        templates = ProductionTemplate.create_defaults_for_model(model_id)
        flash('Utworzono domyślne szablony czasów', 'info')
    
    return render_template('admin/timeline/model_templates.html',
                         model=model,
                         templates=templates)

@timeline_bp.route('/templates/<int:template_id>/update', methods=['POST'])
@login_required
@admin_required
def update_template(template_id):
    """Aktualizuje szablon czasu produkcji"""
    template = ProductionTemplate.query.get_or_404(template_id)
    
    try:
        data = request.get_json()
        
        if 'days_per_unit' in data:
            template.days_per_unit = float(data['days_per_unit'])
        
        if 'setup_days' in data:
            template.setup_days = float(data['setup_days'])
        
        template.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Szablon zaktualizowany pomyślnie'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 400

@timeline_bp.route('/workload')
@login_required
@production_permission_required
def workload_view():
    """Widok obciążenia zespołów"""
    # Pobierz zakres dat
    start_date = request.args.get('start_date', datetime.now().date())
    if isinstance(start_date, str):
        start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
    
    end_date = start_date + timedelta(days=30)
    
    # Pobierz wszystkie zespoły
    teams = db.session.query(ProductionStage.assigned_team).distinct().filter(
        ProductionStage.assigned_team.isnot(None)
    ).all()
    teams = [t[0] for t in teams]
    
    # Dodaj domyślne zespoły
    default_teams = ['Dział Tkanin', 'Spawalnia', 'Dział Pianki', 'Stolarnia', 'Montaż', 'Tapicernia']
    teams = list(set(teams + default_teams))
    teams.sort()
    
    # Oblicz obciążenie dla każdego zespołu
    workload_data = {}
    for team in teams:
        workload_data[team] = TeamWorkload.get_team_availability(team, start_date, end_date)
    
    return render_template('admin/timeline/workload.html',
                         teams=teams,
                         workload_data=workload_data,
                         start_date=start_date,
                         end_date=end_date)

@timeline_bp.route('/reports')
@login_required
@admin_required
def reports():
    """Raporty i analizy"""
    # Statystyki ogólne
    total_schedules = ProductionSchedule.query.count()
    active_schedules = ProductionSchedule.query.filter(
        ProductionSchedule.status.in_(['confirmed', 'in_progress'])
    ).count()
    completed_schedules = ProductionSchedule.query.filter_by(status='completed').count()
    
    # Średni czas realizacji
    avg_duration = db.session.query(
        func.avg(func.extract('day', ProductionSchedule.end_date - ProductionSchedule.start_date))
    ).filter(ProductionSchedule.status == 'completed').scalar() or 0
    
    # Terminowość
    on_time_schedules = db.session.query(ProductionSchedule).join(Project).filter(
        ProductionSchedule.status == 'completed',
        ProductionSchedule.end_date <= Project.deadline
    ).count()
    
    on_time_percentage = 0
    if completed_schedules > 0:
        on_time_percentage = (on_time_schedules / completed_schedules) * 100
    
    # Obciążenie zespołów (ostatnie 30 dni)
    end_date = datetime.now().date()
    start_date = end_date - timedelta(days=30)
    
    team_utilization = db.session.query(
        TeamWorkload.team_name,
        func.avg((TeamWorkload.allocated_hours / TeamWorkload.capacity_hours) * 100).label('avg_utilization')
    ).filter(
        TeamWorkload.date >= start_date,
        TeamWorkload.date <= end_date
    ).group_by(TeamWorkload.team_name).all()
    
    # Najczęstsze opóźnienia
    delayed_stages = db.session.query(
        ProductionStage.stage_name,
        func.count(ProductionStage.id).label('delay_count')
    ).filter(
        ProductionStage.status == 'delayed'
    ).group_by(ProductionStage.stage_name).order_by(func.count(ProductionStage.id).desc()).all()
    
    # Wydajność miesięczna
    monthly_stats = []
    for i in range(6):
        month_date = datetime.now().date() - timedelta(days=i*30)
        month_completed = ProductionSchedule.query.filter(
            ProductionSchedule.status == 'completed',
            func.extract('month', ProductionSchedule.end_date) == month_date.month,
            func.extract('year', ProductionSchedule.end_date) == month_date.year
        ).count()
        
        monthly_stats.append({
            'month': month_date.strftime('%B %Y'),
            'completed': month_completed
        })
    
    monthly_stats.reverse()
    
    return render_template('admin/timeline/reports.html',
                         total_schedules=total_schedules,
                         active_schedules=active_schedules,
                         completed_schedules=completed_schedules,
                         avg_duration=int(avg_duration),
                         on_time_percentage=int(on_time_percentage),
                         team_utilization=team_utilization,
                         delayed_stages=delayed_stages,
                         monthly_stats=monthly_stats)

@timeline_bp.route('/export/<int:schedule_id>')
@login_required
@admin_required
def export_schedule(schedule_id):
    """Eksportuje harmonogram"""
    schedule = ProductionSchedule.query.get_or_404(schedule_id)
    format_type = request.args.get('format', 'pdf')
    
    if format_type == 'excel':
        return _export_to_excel(schedule)
    elif format_type == 'pdf':
        return _export_to_pdf(schedule)
    else:
        flash('Nieobsługiwany format eksportu', 'danger')
        return redirect(url_for('timeline.project_schedule', project_id=schedule.project_id))

# Funkcje pomocnicze

def _get_status_color(status):
    """Zwraca kolor dla statusu"""
    colors = {
        'pending': '#6c757d',
        'in_progress': '#ffc107',
        'completed': '#28a745',
        'delayed': '#dc3545',
        'on_hold': '#17a2b8'
    }
    return colors.get(status, '#6c757d')

def _send_schedule_notifications(schedule):
    """Wysyła powiadomienia o nowym harmonogramie"""
    try:
        # Import Role model
        from ..models import Role
        
        # Powiadom kierowników produkcji
        # Fixed query - join with Role table and filter by Role attributes
        production_managers = User.query.join(Role).filter(
            or_(
                Role.can_manage_production == True,
                Role.name == 'production_manager'
            )
        ).all()
        
        message = f"Utworzono nowy harmonogram dla projektu: {schedule.project.project_code or 'P' + str(schedule.project.id).zfill(4)} - {schedule.project.name}"
        
        for manager in production_managers:
            notification = Notification(
                user_id=manager.id,
                message=message
            )
            db.session.add(notification)
        
        # Powiadom też twórcę projektu
        if schedule.project.created_by and schedule.project.created_by != current_user.id:
            notification = Notification(
                user_id=schedule.project.created_by,
                message=f"Utworzono harmonogram produkcji dla Twojego projektu: {schedule.project.name}"
            )
            db.session.add(notification)
        
        db.session.commit()
    except Exception as e:
        # Log error but don't fail the whole operation
        print(f"Error sending notifications: {str(e)}")
        # Rollback only the notification changes, not the whole transaction
        db.session.rollback()
        # You might want to log this error properly in production
        # app.logger.error(f"Failed to send schedule notifications: {str(e)}")

def _export_to_excel(schedule):
    """Eksportuje harmonogram do Excela"""
    output = io.BytesIO()
    workbook = xlsxwriter.Workbook(output)
    worksheet = workbook.add_worksheet('Harmonogram')
    
    # Style
    header_format = workbook.add_format({
        'bold': True,
        'bg_color': '#4472C4',
        'font_color': 'white',
        'border': 1
    })
    
    date_format = workbook.add_format({
        'num_format': 'dd.mm.yyyy',
        'border': 1
    })
    
    cell_format = workbook.add_format({'border': 1})
    
    # Get project code safely
    project_code = getattr(schedule.project, 'project_code', None) or f'P{schedule.project.id:04d}'
    
    # Informacje o projekcie
    worksheet.write('A1', 'Projekt:', header_format)
    worksheet.write('B1', schedule.project.name, cell_format)
    worksheet.write('A2', 'Kod projektu:', header_format)
    worksheet.write('B2', project_code, cell_format)
    worksheet.write('A3', 'Model:', header_format)
    worksheet.write('B3', schedule.project.model.name if schedule.project.model else 'Brak', cell_format)
    worksheet.write('A4', 'Ilość:', header_format)
    
    # Oblicz całkowitą ilość
    total_qty = schedule.project.quantity
    if hasattr(schedule.project, 'quantity_1person'):
        total_qty = (schedule.project.quantity_1person or 0) + \
                   (schedule.project.quantity_2person or 0) + \
                   (schedule.project.quantity_straponteny or 0)
    
    worksheet.write('B4', total_qty, cell_format)
    worksheet.write('A5', 'Termin dostawy:', header_format)
    if schedule.project.deadline:
        worksheet.write_datetime('B5', schedule.project.deadline, date_format)
    else:
        worksheet.write('B5', 'Nie określono', cell_format)
    
    # Nagłówki tabeli
    headers = ['Etap', 'Planowany start', 'Planowany koniec', 'Czas trwania (dni)', 
               'Status', 'Postęp %', 'Zespół', 'Uwagi']
    for col, header in enumerate(headers):
        worksheet.write(7, col, header, header_format)
    
    # Dane
    row = 8
    for stage in schedule.stages:
        worksheet.write(row, 0, stage.get_display_name(), cell_format)
        worksheet.write_datetime(row, 1, stage.planned_start, date_format)
        worksheet.write_datetime(row, 2, stage.planned_end, date_format)
        worksheet.write(row, 3, float(stage.duration_days), cell_format)
        worksheet.write(row, 4, stage.status, cell_format)
        worksheet.write(row, 5, stage.get_progress_percentage(), cell_format)
        worksheet.write(row, 6, stage.get_team_display(), cell_format)
        worksheet.write(row, 7, stage.notes or '', cell_format)
        row += 1
    
    # Podsumowanie
    row += 2
    worksheet.write(row, 0, 'Podsumowanie:', header_format)
    row += 1
    worksheet.write(row, 0, 'Start produkcji:', cell_format)
    worksheet.write_datetime(row, 1, schedule.start_date, date_format)
    row += 1
    worksheet.write(row, 0, 'Koniec produkcji:', cell_format)
    worksheet.write_datetime(row, 1, schedule.end_date, date_format)
    row += 1
    worksheet.write(row, 0, 'Całkowity czas:', cell_format)
    worksheet.write(row, 1, f"{(schedule.end_date - schedule.start_date).days + 1} dni", cell_format)
    
    # Dostosuj szerokość kolumn
    worksheet.set_column('A:A', 25)
    worksheet.set_column('B:C', 15)
    worksheet.set_column('D:D', 15)
    worksheet.set_column('E:F', 12)
    worksheet.set_column('G:G', 15)
    worksheet.set_column('H:H', 30)
    
    workbook.close()
    output.seek(0)
    
    filename = f'harmonogram_{project_code}_{datetime.now().strftime("%Y%m%d")}.xlsx'
    
    return send_file(
        output,
        as_attachment=True,
        download_name=filename,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )

def _export_to_pdf(schedule):
    """Eksportuje harmonogram do PDF"""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4))
    story = []
    
    # Style
    styles = getSampleStyleSheet()
    title_style = styles['Title']
    heading_style = styles['Heading2']
    
    # Get project code safely
    project_code = getattr(schedule.project, 'project_code', None) or f'P{schedule.project.id:04d}'
    
    # Tytuł
    title = f"Harmonogram produkcji: {project_code} - {schedule.project.name}"
    story.append(Paragraph(title, title_style))
    story.append(Spacer(1, 0.5*inch))
    
    # Informacje o projekcie
    story.append(Paragraph("Informacje o projekcie", heading_style))
    
    total_qty = schedule.project.quantity
    if hasattr(schedule.project, 'quantity_1person'):
        total_qty = (schedule.project.quantity_1person or 0) + \
                   (schedule.project.quantity_2person or 0) + \
                   (schedule.project.quantity_straponteny or 0)
    
    project_data = [
        ['Kod projektu:', project_code],
        ['Model:', schedule.project.model.name if schedule.project.model else 'Brak'],
        ['Ilość:', f"{total_qty} szt."],
        ['Termin dostawy:', schedule.project.deadline.strftime('%d.%m.%Y') if schedule.project.deadline else 'Nie określono'],
        ['Start produkcji:', schedule.start_date.strftime('%d.%m.%Y')],
        ['Koniec produkcji:', schedule.end_date.strftime('%d.%m.%Y')],
        ['Czas trwania:', f"{(schedule.end_date - schedule.start_date).days + 1} dni"]
    ]
    
    project_table = Table(project_data, colWidths=[2*inch, 4*inch])
    project_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.grey),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    story.append(project_table)
    story.append(Spacer(1, 0.5*inch))
    
    # Etapy produkcji
    story.append(Paragraph("Etapy produkcji", heading_style))
    
    stages_data = [['Etap', 'Start', 'Koniec', 'Dni', 'Status', 'Postęp', 'Zespół']]
    for stage in schedule.stages:
        stages_data.append([
            stage.get_display_name(),
            stage.planned_start.strftime('%d.%m.%Y'),
            stage.planned_end.strftime('%d.%m.%Y'),
            str(float(stage.duration_days)),
            stage.status,
            f"{stage.get_progress_percentage()}%",
            stage.get_team_display()
        ])
    
    stages_table = Table(stages_data, colWidths=[2.2*inch, 1.1*inch, 1.1*inch, 0.6*inch, 0.9*inch, 0.8*inch, 1.4*inch])
    stages_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey])
    ]))
    story.append(stages_table)
    
    # Stopka
    story.append(Spacer(1, 0.5*inch))
    footer_text = f"Wygenerowano: {datetime.now().strftime('%d.%m.%Y %H:%M')} przez {current_user.username}"
    story.append(Paragraph(footer_text, styles['Normal']))
    
    # Generuj PDF
    doc.build(story)
    buffer.seek(0)
    
    filename = f'harmonogram_{project_code}_{datetime.now().strftime("%Y%m%d")}.pdf'
    
    return send_file(
        buffer,
        as_attachment=True,
        download_name=filename,
        mimetype='application/pdf'
    )

# API endpoints

@timeline_bp.route('/api/workload/<date>')
@login_required
@production_permission_required
def api_workload(date):
    """API zwracające obciążenie na dany dzień"""
    try:
        date_obj = datetime.strptime(date, '%Y-%m-%d').date()
    except ValueError:
        return jsonify({'error': 'Invalid date format'}), 400
    
    # Znajdź wszystkie aktywne etapy w tym dniu
    stages = ProductionStage.query.join(ProductionSchedule).filter(
        ProductionStage.planned_start <= date_obj,
        ProductionStage.planned_end >= date_obj,
        ProductionSchedule.status.in_(['confirmed', 'in_progress'])
    ).all()
    
    workload = {}
    for stage in stages:
        team = stage.get_team_display()
        if team not in workload:
            workload[team] = []
        
        workload[team].append({
            'project': stage.schedule.project.name,
            'project_code': stage.schedule.project.project_code or f'P{stage.schedule.project.id:04d}',
            'stage': stage.get_display_name(),
            'progress': stage.get_progress_percentage()
        })
    
    return jsonify(workload)

@timeline_bp.route('/api/schedule/<int:schedule_id>/optimize', methods=['POST'])
@login_required
@admin_required
def api_optimize_schedule(schedule_id):
    """API do optymalizacji harmonogramu"""
    schedule = ProductionSchedule.query.get_or_404(schedule_id)
    
    try:
        # Prosta optymalizacja - usuń przerwy między etapami
        current_date = schedule.start_date
        optimized = False
        changes = []
        
        for stage in schedule.stages:
            if stage.planned_start > current_date:
                # Jest przerwa - przesuń etap
                duration = (stage.planned_end - stage.planned_start).days
                old_start = stage.planned_start
                stage.planned_start = current_date
                stage.planned_end = current_date + timedelta(days=duration)
                optimized = True
                
                changes.append({
                    'stage': stage.get_display_name(),
                    'old_start': old_start.strftime('%d.%m.%Y'),
                    'new_start': stage.planned_start.strftime('%d.%m.%Y')
                })
                
                # Zapisz w historii
                schedule.log_change(current_user.id, 'optimized_stage', 
                                  old_value=f"Start: {old_start}", 
                                  new_value=f"Start: {stage.planned_start}",
                                  stage_id=stage.id)
            
            current_date = stage.planned_end + timedelta(days=1)
        
        if optimized:
            old_end_date = schedule.end_date
            schedule.end_date = schedule.stages[-1].planned_end
            
            if hasattr(schedule.project, 'production_end_date'):
                schedule.project.production_end_date = schedule.end_date
            
            db.session.commit()
            
            return jsonify({
                'success': True,
                'message': 'Harmonogram został zoptymalizowany',
                'old_end_date': old_end_date.isoformat(),
                'new_end_date': schedule.end_date.isoformat(),
                'days_saved': (old_end_date - schedule.end_date).days,
                'changes': changes
            })
        else:
            return jsonify({
                'success': True,
                'message': 'Harmonogram jest już optymalny'
            })
            
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@timeline_bp.route('/api/calendar/holidays', methods=['POST'])
@login_required
@admin_required
def api_mark_holidays():
    """API do oznaczania świąt w kalendarzu"""
    data = request.get_json()
    year = data.get('year', datetime.now().year)
    
    try:
        ProductionCalendar.mark_holidays(year)
        return jsonify({
            'success': True,
            'message': f'Oznaczono święta dla roku {year}'
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@timeline_bp.route('/api/stage/<int:stage_id>/details')
@login_required
@production_permission_required
def api_stage_details(stage_id):
    """API zwracające szczegóły etapu"""
    stage = ProductionStage.query.get_or_404(stage_id)
    
    return jsonify({
        'id': stage.id,
        'name': stage.get_display_name(),
        'planned_start': stage.planned_start.strftime('%d.%m.%Y'),
        'planned_end': stage.planned_end.strftime('%d.%m.%Y'),
        'actual_start': stage.actual_start.strftime('%d.%m.%Y') if stage.actual_start else None,
        'actual_end': stage.actual_end.strftime('%d.%m.%Y') if stage.actual_end else None,
        'duration': float(stage.duration_days),
        'status': stage.status,
        'progress': stage.get_progress_percentage(),
        'team': stage.get_team_display(),
        'notes': stage.notes,
        'can_start': stage.can_start()
    })

# Integracja z panelem administratora
@timeline_bp.route('/quick-create/<int:project_id>', methods=['POST'])
@login_required
@admin_required
def quick_create_schedule(project_id):
    """Szybkie tworzenie harmonogramu z dashboardu"""
    project = Project.query.get_or_404(project_id)
    
    if not project.model_id:
        return jsonify({
            'success': False,
            'message': 'Projekt musi mieć przypisany model'
        }), 400
    
    try:
        # Sprawdź czy harmonogram już istnieje
        if ProductionSchedule.query.filter_by(project_id=project_id).first():
            return jsonify({
                'success': False,
                'message': 'Harmonogram już istnieje dla tego projektu'
            }), 400
        
        # Utwórz harmonogram
        schedule = ProductionSchedule(
            project_id=project_id,
            start_date=datetime.now().date(),
            created_by=current_user.id
        )
        db.session.add(schedule)
        db.session.flush()
        
        # Utwórz etapy
        schedule.create_stages()
        schedule.status = 'confirmed'
        
        # Historia
        schedule.log_change(current_user.id, 'quick_created', 
                          new_value=f"Szybkie utworzenie harmonogramu")
        
        db.session.commit()
        
        # Powiadomienia
        _send_schedule_notifications(schedule)
        
        return jsonify({
            'success': True,
            'message': 'Harmonogram został utworzony',
            'redirect': url_for('timeline.project_schedule', project_id=project_id)
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500

def _get_stage_color(stage_name):
    """Zwraca kolor dla etapu produkcji"""
    colors = {
        'tkanina': '#FF6B6B',          # Red
        'metal_ramki': '#4ECDC4',      # Teal
        'pianka': '#FFE66D',           # Yellow
        'sklejka': '#A8E6CF',          # Light Green
        'metal_montaz': '#7FD8FF',     # Light Blue
        'tapicerka': '#C7CEEA',        # Lavender
        'cutting': '#FFA07A',          # Light Salmon
        'milling': '#98D8C8',          # Mint
        'assembly': '#FDCB6E',         # Orange
        'upholstery': '#DDA0DD',       # Plum
        'quality_control': '#B19CD9',  # Purple
        'packaging': '#F0E68C'         # Khaki
    }
    return colors.get(stage_name, '#95A5A6')  # Default gray