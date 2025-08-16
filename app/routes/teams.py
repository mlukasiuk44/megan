# ============================================
# app/routes/teams.py - PROSTE ROZWIĄZANIE BEZ MODELI
# ============================================

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from datetime import datetime, timedelta, date
import calendar
from sqlalchemy import text

from .. import db
from ..models import Project, User

# Blueprint
teams_bp = Blueprint('teams', __name__, url_prefix='/admin/timeline')


@teams_bp.route('/workload')
@login_required
def workload():
    """Kalendarz obciążenia zespołów"""
    year = request.args.get('year', datetime.now().year, type=int)
    month = request.args.get('month', datetime.now().month, type=int)
    
    # Walidacja miesiąca
    if month < 1:
        month = 12
        year -= 1
    elif month > 12:
        month = 1
        year += 1
    
    # Pobierz ekipy
    teams_result = db.session.execute(
        text("SELECT * FROM assembly_teams WHERE is_active = true ORDER BY name")
    ).fetchall()
    
    teams = []
    for row in teams_result:
        teams.append({
            'id': row.id,
            'name': row.name,
            'leader_name': row.leader_name,
            'team_size': row.team_size,
            'specialization': row.specialization,
            'vehicle_type': row.vehicle_type,
            'daily_rate': row.daily_rate
        })
    
    # Kolory dla zespołów
    team_colors = [
        '#3498db', '#e74c3c', '#2ecc71', '#f39c12', 
        '#9b59b6', '#1abc9c', '#34495e', '#e67e22',
        '#d35400', '#c0392b', '#27ae60', '#2980b9'
    ]
    
    team_color_map = {}
    for i, team in enumerate(teams):
        team_color_map[team['id']] = team_colors[i % len(team_colors)]
        team['color'] = team_color_map[team['id']]
    
    # Pobierz kalendarz dla miesiąca
    import calendar as cal_module
    cal = cal_module.monthcalendar(year, month)
    
    # Pierwszy i ostatni dzień miesiąca
    first_day = date(year, month, 1)
    if month == 12:
        last_day = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        last_day = date(year, month + 1, 1) - timedelta(days=1)
    
    # Pobierz przypisania dla miesiąca
    assignments_result = db.session.execute(
        text("""
            SELECT a.*, t.name as team_name, p.name as project_name, p.id as project_id
            FROM assembly_assignments a
            JOIN assembly_teams t ON a.team_id = t.id
            JOIN projects p ON a.project_id = p.id
            WHERE a.status != 'cancelled'
            AND (
                (a.start_date <= :last_day AND a.end_date >= :first_day)
            )
            ORDER BY a.start_date
        """),
        {'first_day': first_day, 'last_day': last_day}
    ).fetchall()
    
    # Debug
    print(f"Znaleziono {len(assignments_result)} przypisań dla {month}/{year}")
    
    assignments = []
    for row in assignments_result:
        assignments.append({
            'team_id': row.team_id,
            'team_name': row.team_name,
            'project_id': row.project_id,
            'project_name': row.project_name,
            'start_date': row.start_date,
            'end_date': row.end_date,
            'location': row.location,
            'status': row.status
        })
    
    # Przygotuj dane kalendarza - używamy standardowego kalendarza Python
    calendar_data = []
    
    for week in cal:
        week_data = []
        for day_num in week:
            if day_num == 0:
                # Pusty dzień (z innego miesiąca)
                week_data.append(None)
            else:
                current_date = date(year, month, day_num)
                day_assignments = []
                
                # Znajdź przypisania dla tego dnia
                for assignment in assignments:
                    # Konwertuj daty jeśli to konieczne
                    if isinstance(assignment['start_date'], str):
                        start = datetime.strptime(assignment['start_date'], '%Y-%m-%d').date()
                        end = datetime.strptime(assignment['end_date'], '%Y-%m-%d').date()
                    else:
                        start = assignment['start_date']
                        end = assignment['end_date']
                    
                    # Sprawdź czy przypisanie obejmuje ten dzień
                    if start <= current_date <= end:
                        day_assignments.append({
                            'team': assignment['team_name'],
                            'team_color': team_color_map.get(assignment['team_id'], '#95a5a6'),
                            'project': assignment['project_name'],
                            'project_id': assignment['project_id'],
                            'status': assignment['status'],
                            'location': assignment['location']
                        })
                
                week_data.append({
                    'day': day_num,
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
    
    # Polskie nazwy miesięcy
    polish_months = {
        1: 'Styczeń', 2: 'Luty', 3: 'Marzec', 4: 'Kwiecień',
        5: 'Maj', 6: 'Czerwiec', 7: 'Lipiec', 8: 'Sierpień',
        9: 'Wrzesień', 10: 'Październik', 11: 'Listopad', 12: 'Grudzień'
    }
    
    return render_template('admin/timeline/workload.html',
                         teams=teams,
                         calendar_data=calendar_data,
                         year=year,
                         month=month,
                         month_name=polish_months[month],
                         prev_year=prev_year,
                         prev_month=prev_month,
                         next_year=next_year,
                         next_month=next_month)

@teams_bp.route('/teams-list')
@login_required
def teams_list():
    """Lista ekip"""
    teams_result = db.session.execute(
        text("SELECT * FROM assembly_teams WHERE is_active = true ORDER BY name")
    ).fetchall()
    
    teams = []
    for row in teams_result:
        teams.append({
            'id': row.id,
            'name': row.name,
            'leader_name': row.leader_name,
            'leader_phone': row.leader_phone,
            'leader_email': row.leader_email,
            'team_size': row.team_size,
            'specialization': row.specialization,
            'vehicle_type': row.vehicle_type,
            'daily_rate': row.daily_rate,
            'notes': row.notes
        })
    
    return render_template('admin/timeline/teams_manage.html', teams=teams)


@teams_bp.route('/teams/new', methods=['GET', 'POST'])
@login_required
def teams_new():
    """Tworzenie nowej ekipy"""
    if request.method == 'POST':
        db.session.execute(
            text("""
                INSERT INTO assembly_teams 
                (name, leader_name, leader_phone, leader_email, team_size, 
                 specialization, vehicle_type, vehicle_registration, daily_rate, notes)
                VALUES 
                (:name, :leader_name, :leader_phone, :leader_email, :team_size,
                 :specialization, :vehicle_type, :vehicle_registration, :daily_rate, :notes)
            """),
            {
                'name': request.form.get('name'),
                'leader_name': request.form.get('leader_name'),
                'leader_phone': request.form.get('leader_phone'),
                'leader_email': request.form.get('leader_email'),
                'team_size': int(request.form.get('team_size', 2)),
                'specialization': request.form.get('specialization'),
                'vehicle_type': request.form.get('vehicle_type'),
                'vehicle_registration': request.form.get('vehicle_registration'),
                'daily_rate': float(request.form.get('daily_rate', 0)) if request.form.get('daily_rate') else None,
                'notes': request.form.get('notes')
            }
        )
        db.session.commit()
        flash('Ekipa została utworzona.', 'success')
        return redirect(url_for('teams.teams_list'))
    
    return render_template('admin/timeline/team_create.html')


@teams_bp.route('/teams/<int:team_id>/edit', methods=['GET', 'POST'])
@login_required
def teams_edit(team_id):
    """Edycja ekipy"""
    if request.method == 'GET':
        team = db.session.execute(
            text("SELECT * FROM assembly_teams WHERE id = :id"),
            {'id': team_id}
        ).first()
        
        if not team:
            flash('Ekipa nie istnieje.', 'danger')
            return redirect(url_for('teams.teams_list'))
        
        return render_template('admin/timeline/team_edit.html', team=team)
    
    else:  # POST
        db.session.execute(
            text("""
                UPDATE assembly_teams 
                SET name = :name,
                    leader_name = :leader_name,
                    leader_phone = :leader_phone,
                    leader_email = :leader_email,
                    team_size = :team_size,
                    specialization = :specialization,
                    vehicle_type = :vehicle_type,
                    vehicle_registration = :vehicle_registration,
                    daily_rate = :daily_rate,
                    notes = :notes,
                    updated_at = :updated_at
                WHERE id = :id
            """),
            {
                'id': team_id,
                'name': request.form.get('name'),
                'leader_name': request.form.get('leader_name'),
                'leader_phone': request.form.get('leader_phone'),
                'leader_email': request.form.get('leader_email'),
                'team_size': int(request.form.get('team_size', 2)),
                'specialization': request.form.get('specialization'),
                'vehicle_type': request.form.get('vehicle_type'),
                'vehicle_registration': request.form.get('vehicle_registration'),
                'daily_rate': float(request.form.get('daily_rate', 0)) if request.form.get('daily_rate') else None,
                'notes': request.form.get('notes'),
                'updated_at': datetime.utcnow()
            }
        )
        db.session.commit()
        flash('Ekipa została zaktualizowana.', 'success')
        return redirect(url_for('teams.teams_list'))


@teams_bp.route('/teams/<int:team_id>/delete', methods=['POST'])
@login_required
def teams_delete(team_id):
    """Usuwanie ekipy"""
    db.session.execute(
        text("UPDATE assembly_teams SET is_active = false WHERE id = :id"),
        {'id': team_id}
    )
    db.session.commit()
    flash('Ekipa została usunięta.', 'success')
    return redirect(url_for('teams.teams_list'))


@teams_bp.route('/project/<int:project_id>/assign', methods=['GET', 'POST'])
@login_required
def assign_to_project(project_id):
    """Przypisanie ekipy do projektu"""
    from ..models import Project
    project = Project.query.get_or_404(project_id)
    
    if request.method == 'POST':
        team_id = request.form.get('team_id', type=int)
        start_date = request.form.get('start_date')
        end_date = request.form.get('end_date')
        
        if not all([team_id, start_date, end_date]):
            flash('Wypełnij wszystkie wymagane pola.', 'danger')
            return redirect(request.url)
        
        # Sprawdź czy ekipa nie jest już zajęta w tym okresie
        conflict_check = db.session.execute(
            text("""
                SELECT COUNT(*) as count
                FROM assembly_assignments
                WHERE team_id = :team_id
                AND status != 'cancelled'
                AND (
                    (start_date <= :start_date AND end_date >= :start_date)
                    OR (start_date <= :end_date AND end_date >= :end_date)
                    OR (start_date >= :start_date AND end_date <= :end_date)
                )
            """),
            {
                'team_id': team_id,
                'start_date': start_date,
                'end_date': end_date
            }
        ).first()
        
        if conflict_check.count > 0:
            flash('Ekipa jest już zajęta w wybranym okresie!', 'warning')
            return redirect(request.url)
        
        # Dodaj przypisanie
        db.session.execute(
            text("""
                INSERT INTO assembly_assignments 
                (team_id, project_id, start_date, end_date, location, 
                 contact_person, contact_phone, status, notes, created_by, created_at)
                VALUES 
                (:team_id, :project_id, :start_date, :end_date, :location,
                 :contact_person, :contact_phone, 'planned', :notes, :created_by, :created_at)
            """),
            {
                'team_id': team_id,
                'project_id': project_id,
                'start_date': start_date,
                'end_date': end_date,
                'location': request.form.get('location', ''),
                'contact_person': request.form.get('contact_person', ''),
                'contact_phone': request.form.get('contact_phone', ''),
                'notes': request.form.get('notes', ''),
                'created_by': current_user.id,
                'created_at': datetime.utcnow()
            }
        )
        db.session.commit()
        
        flash('Ekipa została przypisana do projektu.', 'success')
        return redirect(url_for('project.details', id=project_id))
    
    # GET - pokaż formularz
    teams = db.session.execute(
        text("SELECT * FROM assembly_teams WHERE is_active = true ORDER BY name")
    ).fetchall()
    
    # Pobierz istniejące przypisania dla tego projektu
    existing_assignments = db.session.execute(
        text("""
            SELECT a.*, t.name as team_name
            FROM assembly_assignments a
            JOIN assembly_teams t ON a.team_id = t.id
            WHERE a.project_id = :project_id
            AND a.status != 'cancelled'
            ORDER BY a.start_date
        """),
        {'project_id': project_id}
    ).fetchall()
    
    return render_template('admin/timeline/assign_team.html', 
                         project=project, 
                         teams=teams,
                         existing_assignments=existing_assignments)


@teams_bp.route('/assignment/<int:assignment_id>/cancel', methods=['POST'])
@login_required
def cancel_assignment(assignment_id):
    """Anulowanie przypisania ekipy"""
    # Pobierz przypisanie
    assignment = db.session.execute(
        text("SELECT * FROM assembly_assignments WHERE id = :id"),
        {'id': assignment_id}
    ).first()
    
    if not assignment:
        flash('Przypisanie nie istnieje.', 'danger')
        return redirect(url_for('teams.workload'))
    
    # Anuluj przypisanie
    db.session.execute(
        text("UPDATE assembly_assignments SET status = 'cancelled' WHERE id = :id"),
        {'id': assignment_id}
    )
    db.session.commit()
    
    flash('Przypisanie zostało anulowane.', 'success')
    return redirect(url_for('project.details', id=assignment.project_id))


@teams_bp.route('/assignments')
@login_required
def assignments_list():
    """Lista wszystkich przypisań"""
    assignments = db.session.execute(
        text("""
            SELECT a.*, t.name as team_name, p.name as project_name
            FROM assembly_assignments a
            JOIN assembly_teams t ON a.team_id = t.id
            JOIN projects p ON a.project_id = p.id
            WHERE a.status != 'cancelled'
            ORDER BY a.start_date DESC
        """)
    ).fetchall()
    
    return render_template('admin/timeline/assignments_list.html', assignments=assignments)