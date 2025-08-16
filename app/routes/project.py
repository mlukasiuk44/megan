# routes/project.py
import os
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from datetime import datetime
from sqlalchemy import asc, desc
import sqlalchemy as sa


from .. import db
from ..models import Project, ChairModel, Part, ProjectPart, ModelPart, Notification, Ticket, User, TicketHistory, ProjectConfiguration
from ..forms.project import ProjectForm, TicketForm
from ..services.part_calculator import calculate_required_parts
from ..services.notification_service import notify_admin_about_new_project

project_bp = Blueprint('project', __name__, url_prefix='/projects')


@project_bp.route('/')
@login_required
def list():
    # Get parameters from query string
    show_archived = request.args.get('archived', 'false').lower() == 'true'
    sort_by = request.args.get('sort', 'created')  # created, deadline, priority
    order = request.args.get('order', 'desc')  # asc, desc
    
    # Build base query - POPRAWKA: Worker też widzi wszystkie projekty
    if current_user.is_administrator() or current_user.role.name == 'worker':
        # Administrator i Worker widzą WSZYSTKIE projekty
        query = Project.query
    else:
        # Manager widzi tylko swoje projekty
        query = Project.query.filter_by(created_by=current_user.id)
    
    # Filter by archive status - check if column exists
    try:
        if show_archived:
            query = query.filter_by(is_archived=True)
        else:
            query = query.filter_by(is_archived=False)
    except Exception as e:
        # If is_archived column doesn't exist yet, show all projects
        print(f"Archive column error: {e}")
    
    # Apply sorting
    if sort_by == 'deadline':
        if order == 'asc':
            query = query.order_by(asc(Project.deadline))
        else:
            query = query.order_by(desc(Project.deadline))
    elif sort_by == 'priority':
        # Custom priority ordering: very_urgent first, then urgent, then normal
        priority_order = sa.case(
            (Project.priority == 'very_urgent', 1),
            (Project.priority == 'urgent', 2),
            (Project.priority == 'normal', 3),
            else_=4
        )
        if order == 'asc':
            query = query.order_by(desc(priority_order), asc(Project.deadline))
        else:
            query = query.order_by(asc(priority_order), asc(Project.deadline))
    else:  # default: sort by created_at
        if order == 'asc':
            query = query.order_by(asc(Project.created_at))
        else:
            query = query.order_by(desc(Project.created_at))
    
    projects = query.all()
    
    return render_template('project/list.html', 
                          title='Projects', 
                          projects=projects,
                          show_archived=show_archived,
                          sort_by=sort_by,
                          order=order)


# Zaktualizowana funkcja new w routes/project.py

@project_bp.route('/new', methods=['GET', 'POST'])
@login_required
def new():
    # Wszyscy mogą tworzyć projekty (Administrator, Manager, Worker)
    form = ProjectForm()
    
    # Debug - sprawdź czy to POST
    if request.method == 'POST':
        print("POST request received")
        print(f"Form data: {request.form}")
        print(f"Form errors before validation: {form.errors}")
    
    if form.validate_on_submit():
        print("Form validated successfully!")
        try:
            # Create new project with status 'submitted'
            project = Project(
                name=form.name.data,
                client_name=form.client_name.data,
                quantity=form.quantity.data,
                quantity_1person=form.quantity_1person.data or 0,
                quantity_2person=form.quantity_2person.data or 0,
                quantity_straponteny=form.quantity_straponteny.data or 0,
                deadline=form.deadline.data,
                priority=form.priority.data,
                assembly_required=form.assembly_required.data,
                mounting_to_floor=form.mounting_to_floor.data,
                hall_slope_percentage=form.hall_slope_percentage.data or 0,
                additional_notes=form.additional_notes.data,
                created_by=current_user.id,
                status='submitted'
            )
            
            # Handle hall plan PDF upload
            if form.hall_plan.data:
                filename = secure_filename(f"hall_{datetime.now().strftime('%Y%m%d%H%M%S')}_{form.hall_plan.data.filename}")
                hall_plan_path = os.path.join(current_app.config['HALL_PLANS_FOLDER'], filename)
                os.makedirs(os.path.dirname(hall_plan_path), exist_ok=True)
                form.hall_plan.data.save(hall_plan_path)
                project.hall_plan_path = filename
            
            # Handle technical drawing upload
            if form.technical_drawing_path.data:
                filename = secure_filename(f"tech_{datetime.now().strftime('%Y%m%d%H%M%S')}_{form.technical_drawing_path.data.filename}")
                tech_path = os.path.join(current_app.config['UPLOAD_FOLDER'], 'technical_drawings', filename)
                os.makedirs(os.path.dirname(tech_path), exist_ok=True)
                form.technical_drawing_path.data.save(tech_path)
                project.technical_drawing_path = filename
            
            db.session.add(project)
            db.session.flush()  # Flush aby uzyskać ID projektu
            print(f"Project created with ID: {project.id}")
            
            # Utwórz konfigurację projektu z danych formularza
            configuration = ProjectConfiguration(
                project_id=project.id,
                # Zagłówek
                has_headrest=form.has_headrest.data,
                # Siedzisko
                seat_type=form.seat_type.data if form.seat_type.data else None,
                seat_foam_type=form.seat_foam_type.data if form.seat_foam_type.data else None,
                seat_frame=form.seat_frame.data,
                seat_cover=form.seat_cover.data if form.seat_cover.data else None,
                seat_width=form.seat_width.data,
                seat_depth=form.seat_depth.data,
                # Oparcie
                backrest_height=form.backrest_height.data,
                backrest_type=form.backrest_type.data if form.backrest_type.data else None,
                backrest_foam_type=form.backrest_foam_type.data if form.backrest_foam_type.data else None,
                backrest_frame=form.backrest_frame.data,
                backrest_cover=form.backrest_cover.data if form.backrest_cover.data else None,
                # Tkanina
                fabric_type=form.fabric_type.data if form.fabric_type.data else None,
                stitching_pattern=form.stitching_pattern.data if form.stitching_pattern.data else None,
                # Podłokietniki
                armrest_type=form.armrest_type.data if form.armrest_type.data else None,
                armrest_insert=form.armrest_insert.data,
                # Akcesoria
                side_panels=form.side_panels.data if form.side_panels.data else None,
                cup_holders=form.cup_holders.data if form.cup_holders.data else None,
                has_table=form.has_table.data,
                has_writing_pad=form.has_writing_pad.data,
                # Kolory
                metal_color=form.metal_color.data if form.metal_color.data else None,
                wood_color=form.wood_color.data if form.wood_color.data else None,
                # Wysokość
                total_height=form.total_height.data,
                # Numeracja miejsc
                has_seat_numbers=form.has_seat_numbers.data,
                seat_number_type=form.seat_number_type.data if form.seat_number_type.data else None,
                seat_number_location=form.seat_number_location.data if form.seat_number_location.data else None,
                # Numeracja rzędów
                has_row_numbers=form.has_row_numbers.data,
                row_number_type=form.row_number_type.data if form.row_number_type.data else None,
                row_number_location=form.row_number_location.data if form.row_number_location.data else None,
                # Metoda numeracji
                numeration_method=form.numeration_method.data if form.numeration_method.data else None,
                numeration_color=form.numeration_color.data if form.numeration_color.data else None,
                # Spowalniacz
                has_retarder=form.has_retarder.data,
                retarder_type=form.retarder_type.data if form.retarder_type.data else None,
                # NOWE - Specyfikacja części
                manual_parts_specification=form.manual_parts_specification.data if form.manual_parts_specification.data else None
            )
            
            db.session.add(configuration)
            db.session.commit()
            print("Configuration saved successfully!")
            
            # Notify administrators about new project
            notify_admin_about_new_project(project)
            
            flash(f'Projekt {project.name} został utworzony wraz z pełną konfiguracją i oczekuje na zatwierdzenie przez administratora.', 'success')
            
            # Manager wraca do listy, inni mogą zobaczyć szczegóły
            if current_user.role.name == 'Manager':
                return redirect(url_for('project.list'))
            else:
                return redirect(url_for('project.details', id=project.id))
                
        except Exception as e:
            db.session.rollback()
            print(f"Error creating project: {str(e)}")
            flash(f'Błąd podczas tworzenia projektu: {str(e)}', 'danger')
    else:
        # Jeśli walidacja nie przeszła, wyświetl błędy
        if request.method == 'POST':
            print(f"Form validation failed. Errors: {form.errors}")
            for field_name, errors in form.errors.items():
                for error in errors:
                    flash(f'{field_name}: {error}', 'danger')
    
    return render_template('project/new.html', title='Nowy Projekt', form=form)


@project_bp.route('/<int:id>')
@login_required
def details(id):
    project = Project.query.get_or_404(id)
    
    # Manager nie ma dostępu do szczegółów projektu
    if current_user.role.name == 'Manager':
        flash('Nie masz dostępu do szczegółów projektu.', 'danger')
        return redirect(url_for('project.list'))
    
    # Administrator i Worker mają dostęp
    
    # Get recent tickets
    recent_tickets = project.tickets.order_by(Ticket.created_at.desc()).limit(5).all()
    
    return render_template('project/details.html', 
                          title=project.name, 
                          project=project,
                          recent_tickets=recent_tickets,
                          date=datetime)


@project_bp.route('/<int:id>/tickets', methods=['GET', 'POST'])
@login_required
def tickets(id):
    project = Project.query.get_or_404(id)
    
    # Manager nie ma dostępu do zgłoszeń
    if current_user.role.name == 'Manager':
        flash('Nie masz dostępu do zgłoszeń projektu.', 'danger')
        return redirect(url_for('project.list'))
    
    # Administrator i Worker mają dostęp
    
    # Mark all tickets as read when viewing the page
    unread_tickets = Ticket.query.filter_by(project_id=project.id, is_read=False).all()
    for ticket in unread_tickets:
        ticket.is_read = True
    db.session.commit()
    
    form = TicketForm()
    
    # Populate assigned_to choices with users
    users = User.query.all()
    form.assigned_to.choices = [(0, '-- Nieprzypisane --')] + [(u.id, u.username) for u in users]
    
    if form.validate_on_submit():
        ticket = Ticket(
            project_id=project.id,
            title=form.title.data,
            description=form.description.data,
            status='open',
            priority='normal',
            assigned_to=form.assigned_to.data if form.assigned_to.data != 0 else None,
            created_by=current_user.id
        )
        
        db.session.add(ticket)
        db.session.flush()  # Get ticket ID
        
        # Add history entry
        ticket.add_history(current_user.id, 'created', f'Utworzono zgłoszenie: {ticket.title}')
        
        if ticket.assigned_to:
            ticket.add_history(current_user.id, 'assigned', f'Przypisano do: {ticket.assignee.username}')
        
        db.session.commit()
        
        flash('Zgłoszenie zostało utworzone.', 'success')
        return redirect(url_for('project.tickets', id=project.id))
    
    tickets = Ticket.query.filter_by(project_id=project.id).order_by(Ticket.created_at.desc()).all()
    
    return render_template('project/tickets.html', 
                          title=f'Zgłoszenia - {project.name}', 
                          project=project,
                          tickets=tickets,
                          form=form)


@project_bp.route('/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit(id):
    project = Project.query.get_or_404(id)
    
    # Tylko administrator może edytować projekty
    if not current_user.is_administrator():
        flash('Tylko administrator może edytować projekty.', 'danger')
        return redirect(url_for('project.list'))
    
    # Check if project is in a state that can be edited
    if project.status not in ['submitted', 'rejected']:
        flash('Ten projekt nie może być edytowany, ponieważ został już zatwierdzony.', 'warning')
        return redirect(url_for('project.details', id=project.id))
    
    form = ProjectForm(obj=project)
    form.model_id.choices = [(m.id, m.name) for m in ChairModel.query.all()]
    
    if form.validate_on_submit():
        project.name = form.name.data
        project.model_id = form.model_id.data
        project.quantity = form.quantity.data
        project.assembly_required = form.assembly_required.data
        project.deadline = form.deadline.data
        project.priority = form.priority.data
        
        # Handle model image upload
        if form.image.data:
            filename = secure_filename(f"project_{datetime.now().strftime('%Y%m%d%H%M%S')}_{form.image.data.filename}")
            image_path = os.path.join(current_app.config['MODEL_IMAGES_FOLDER'], filename)
            form.image.data.save(image_path)
            project.image_path = filename
        
        # Handle hall plan PDF upload
        if form.hall_plan.data:
            filename = secure_filename(f"hall_{datetime.now().strftime('%Y%m%d%H%M%S')}_{form.hall_plan.data.filename}")
            hall_plan_path = os.path.join(current_app.config['HALL_PLANS_FOLDER'], filename)
            form.hall_plan.data.save(hall_plan_path)
            project.hall_plan_path = filename
        
        # If previously rejected, change status back to submitted
        if project.status == 'rejected':
            project.status = 'submitted'
            
            # Notify administrators about resubmitted project
            notify_admin_about_new_project(project, is_resubmission=True)
        
        db.session.commit()
        
        # Recalculate required parts
        chair_model = ChairModel.query.get(form.model_id.data)
        required_parts = calculate_required_parts(chair_model, form.quantity.data, form.rows.data)
        
        # Delete existing project parts and add new ones
        ProjectPart.query.filter_by(project_id=project.id).delete()
        
        for part_id, quantity in required_parts.items():
            project_part = ProjectPart(
                project_id=project.id,
                part_id=part_id,
                required_quantity=quantity,
                status='pending'  # Reset status to pending
            )
            db.session.add(project_part)
        
        db.session.commit()
        
        flash(f'Projekt {project.name} został zaktualizowany.', 'success')
        return redirect(url_for('project.details', id=project.id))
    
    # Populate rows field based on model analysis
    if project.quantity > 0:
        # Calculate rows based on model parts and quantity
        legs_count = sum([1 for part in project.parts if part.part.model_parts.filter_by(is_leg=True).first()])
        if legs_count > 0:
            form.rows.data = legs_count - 1
    
    return render_template('project/edit.html', title='Edytuj Projekt', form=form, project=project)


@project_bp.route('/<int:id>/delete', methods=['POST'])
@login_required
def delete(id):
    project = Project.query.get_or_404(id)
    
    # Tylko administrator może usuwać projekty
    if not current_user.is_administrator():
        flash('Tylko administrator może usuwać projekty.', 'danger')
        return redirect(url_for('project.list'))
    
    # Check if project is in a state that can be deleted
    if project.status not in ['submitted', 'rejected']:
        flash('Ten projekt nie może być usunięty, ponieważ został już zatwierdzony.', 'warning')
        return redirect(url_for('project.details', id=project.id))
    
    # Delete all related data
    ProjectPart.query.filter_by(project_id=project.id).delete()
    Ticket.query.filter_by(project_id=project.id).delete()
    
    # Delete project
    db.session.delete(project)
    db.session.commit()
    
    flash('Projekt został usunięty.', 'success')
    return redirect(url_for('project.list'))


@project_bp.route('/<int:id>/archive', methods=['POST'])
@login_required
def archive(id):
    project = Project.query.get_or_404(id)
    
    # Tylko administrator może archiwizować projekty
    if not current_user.is_administrator():
        flash('Tylko administrator może archiwizować projekty.', 'danger')
        return redirect(url_for('project.list'))
    
    try:
        # Archive the project
        project.is_archived = True
        project.archived_at = datetime.utcnow()
        db.session.commit()
        flash(f'Projekt {project.name} został zarchiwizowany.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Błąd archiwizacji projektu: Funkcja archiwizacji wymaga migracji bazy danych. Uruchom: flask db upgrade', 'danger')
        print(f"Archive error: {e}")
    
    return redirect(url_for('project.list'))


@project_bp.route('/<int:id>/unarchive', methods=['POST'])
@login_required
def unarchive(id):
    project = Project.query.get_or_404(id)
    
    # Tylko administrator może przywracać projekty z archiwum
    if not current_user.is_administrator():
        flash('Tylko administrator może przywracać projekty z archiwum.', 'danger')
        return redirect(url_for('project.list'))
    
    # Unarchive the project
    project.is_archived = False
    project.archived_at = None
    db.session.commit()
    
    flash(f'Projekt {project.name} został przywrócony z archiwum.', 'success')
    return redirect(url_for('project.list', archived='true'))


@project_bp.route('/<int:id>/set_priority/<string:priority>', methods=['POST'])
@login_required
def set_priority(id, priority):
    project = Project.query.get_or_404(id)
    
    # Check if user has access to this project
    if not current_user.is_administrator():
        flash('Tylko administratorzy mogą zmieniać priorytet projektów.', 'danger')
        return redirect(url_for('project.list'))
    
    # Validate priority
    if priority not in ['normal', 'urgent', 'very_urgent']:
        flash('Nieprawidłowy priorytet.', 'danger')
        return redirect(url_for('project.details', id=project.id))
    
    project.priority = priority
    db.session.commit()
    
    flash(f'Priorytet projektu {project.name} został zmieniony na {project.get_priority_display()}.', 'success')
    return redirect(url_for('project.list'))


@project_bp.route('/<int:project_id>/ticket/<int:ticket_id>/update/<string:status>', methods=['POST'])
@login_required
def update_ticket_status(project_id, ticket_id, status):
    project = Project.query.get_or_404(project_id)
    ticket = Ticket.query.get_or_404(ticket_id)
    
    # Manager nie ma dostępu do zgłoszeń
    if current_user.role.name == 'Manager':
        flash('Nie masz dostępu do zgłoszeń projektu.', 'danger')
        return redirect(url_for('project.list'))
    
    # Verify ticket belongs to project
    if ticket.project_id != project.id:
        flash('Nieprawidłowe zgłoszenie.', 'danger')
        return redirect(url_for('project.tickets', id=project.id))
    
    old_status = ticket.status
    
    # Update ticket status
    if status in ['open', 'in_progress', 'closed']:
        ticket.status = status
        ticket.updated_at = datetime.utcnow()
        
        if status == 'closed':
            ticket.closed_at = datetime.utcnow()
        
        # Add history entry
        ticket.add_history(
            current_user.id, 
            'status_changed', 
            f'Status zmieniony z {old_status} na {status}'
        )
        
        db.session.commit()
        flash(f'Status zgłoszenia został zmieniony na {ticket.get_status_display()}.', 'success')
    else:
        flash('Nieprawidłowy status.', 'danger')
    
    return redirect(url_for('project.tickets', id=project.id))


@project_bp.route('/ticket/<int:ticket_id>/close', methods=['POST'])
@login_required
def close_ticket(ticket_id):
    ticket = Ticket.query.get_or_404(ticket_id)
    project = ticket.project
    
    # Manager nie ma dostępu do zgłoszeń
    if current_user.role.name == 'Manager':
        flash('Nie masz dostępu do zgłoszeń projektu.', 'danger')
        return redirect(url_for('project.list'))
    
    ticket.status = 'closed'
    db.session.commit()
    
    flash('Zgłoszenie zostało zamknięte.', 'success')
    return redirect(url_for('project.tickets', id=project.id))