from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app, jsonify
from flask_login import login_required, current_user
from functools import wraps
import os
from werkzeug.utils import secure_filename
from datetime import datetime
from flask import current_app
from decimal import Decimal
from ..forms.admin import ProjectCostForm, SinglePartCostForm, PartCostForm
from ..models import ProjectConfiguration
from ..models import ProjectManualPart
from app.models import Invoice, InvoiceItem, ProjectFinancials
from ..models import ProductionSchedule, ProductionStage, ProductionTemplate
from ..forms.admin import ProjectConfigurationForm

# USUNIĘTY import ProjectConfigurationForm

from .. import db
from ..models import User, Role, Part, PartCategory, Supplier, ChairModel, Project, Notification, ModelPart, ProjectPart, ProjectPartPrice, ProjectStatistics, PartsOrder, PartsOrderItem
from ..forms.admin import UserForm, PartCategoryForm, PartForm, SupplierForm, ChairModelForm, ModelPartForm
from ..models import ProductionSchedule, ProductionStage, ProductionTemplate

 
admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_administrator():
            flash('Musisz być administratorem, aby uzyskać dostęp do tej strony.', 'danger')
            return redirect(url_for('project.list'))
        return f(*args, **kwargs)
    return decorated_function


# Zaktualizuj funkcję dashboard w routes/admin.py

@admin_bp.route('/')
@admin_bp.route('/dashboard')
@login_required
def dashboard():
    if not current_user.is_administrator():
        flash('Brak dostępu do panelu administratora.', 'danger')
        return redirect(url_for('main.index'))
    
    # Istniejące liczniki
    users_count = User.query.count()
    parts_count = Part.query.count()
    models_count = ChairModel.query.count()
    projects_count = Project.query.count()
    
    # Pending items
    pending_projects = Project.query.filter_by(status='submitted').count()
    pending_parts = ProjectPart.query.filter_by(status='submitted').count()
    pending_manual_parts = ProjectManualPart.query.filter_by(status='submitted').count()
    
    # NOWE - Licznik zamówień części do zatwierdzenia
    pending_orders_count = PartsOrder.query.filter_by(status='pending').count()
    
    # Faktury
    invoices_count = Invoice.query.count() if 'Invoice' in globals() else 0
    pending_invoices = Invoice.query.filter_by(status='draft').count() if 'Invoice' in globals() else 0
    recent_invoices = Invoice.query.order_by(Invoice.created_at.desc()).limit(5).all() if 'Invoice' in globals() else []
    
    # Harmonogramy
    active_schedules_count = ProductionSchedule.query.filter_by(status='active').count() if 'ProductionSchedule' in globals() else 0
    delayed_stages = ProductionStage.query.filter(
        ProductionStage.status == 'in_progress',
        ProductionStage.planned_end < datetime.now().date()
    ).count() if 'ProductionStage' in globals() else 0
    projects_without_schedule = Project.query.filter_by(status='approved').filter(
        ~Project.id.in_(db.session.query(ProductionSchedule.project_id))
    ).count() if 'ProductionSchedule' in globals() else 0
    
    # Finansowe
    total_costs = db.session.query(db.func.sum(ProjectPartPrice.price * ProjectPart.required_quantity))\
        .join(ProjectPart, ProjectPartPrice.part_id == ProjectPart.part_id)\
        .filter(ProjectPartPrice.project_id == ProjectPart.project_id)\
        .scalar() or 0
    
    total_invoice_costs = db.session.query(db.func.sum(Invoice.total_amount))\
        .filter(Invoice.status == 'paid').scalar() or 0 if 'Invoice' in globals() else 0
    
    # Projekty zatwierdzone (do modali)
    approved_projects = Project.query.filter_by(status='approved').all()
    
    return render_template('admin/dashboard.html',
                          title='Panel administracyjny',
                          users_count=users_count,
                          parts_count=parts_count,
                          models_count=models_count,
                          projects_count=projects_count,
                          pending_projects=pending_projects,
                          pending_parts=pending_parts,
                          pending_manual_parts=pending_manual_parts,
                          pending_orders_count=pending_orders_count,  # NOWE
                          invoices_count=invoices_count,
                          pending_invoices=pending_invoices,
                          recent_invoices=recent_invoices,
                          active_schedules_count=active_schedules_count,
                          delayed_stages=delayed_stages,
                          projects_without_schedule=projects_without_schedule,
                          total_costs=total_costs,
                          total_invoice_costs=total_invoice_costs,
                          approved_projects=approved_projects,
                          now=datetime.now())

# Dodaj nową funkcję do szybkiego tworzenia harmonogramu
@admin_bp.route('/project/<int:project_id>/quick-schedule', methods=['POST'])
@login_required
@admin_required
def quick_create_schedule(project_id):
    """Szybkie tworzenie harmonogramu dla projektu"""
    from ..models import ProductionSchedule
    
    project = Project.query.get_or_404(project_id)
    
    # Sprawdź czy projekt ma model
    if not project.model_id:
        flash('Projekt musi mieć przypisany model aby utworzyć harmonogram', 'warning')
        return redirect(url_for('project.details', id=project_id))
    
    # Sprawdź czy harmonogram już istnieje
    if ProductionSchedule.query.filter_by(project_id=project_id).first():
        flash('Harmonogram już istnieje dla tego projektu', 'info')
        return redirect(url_for('timeline.project_schedule', project_id=project_id))
    
    # Przekieruj do tworzenia harmonogramu
    return redirect(url_for('timeline.project_schedule', project_id=project_id))
# User management routes
@admin_bp.route('/users')
@login_required
@admin_required
def users_list():
    users = User.query.all()
    return render_template('admin/users.html', title='Zarządzanie użytkownikami', users=users)

# Dodaj te funkcje do routes/admin.py

# Na początku pliku dodaj import


# Dodaj te nowe funkcje

@admin_bp.route('/pending-manual-parts')
@login_required
@admin_required
def pending_manual_parts():
    """Lista ręcznych części oczekujących na zatwierdzenie"""
    parts = ProjectManualPart.query.filter_by(status='submitted').order_by(ProjectManualPart.created_at.desc()).all()
    
    # Dodaj informacje o projekcie
    for part in parts:
        part.project = Project.query.get(part.project_id)
        if part.created_by:
            part.creator = User.query.get(part.created_by)
    
    return render_template('admin/pending_manual_parts.html',
                          title='Oczekujące części ręczne',
                          parts=parts)

@admin_bp.route('/approve-manual-part/<int:part_id>', methods=['POST'])
@login_required
@admin_required
def approve_manual_part(part_id):
    """Zatwierdź ręczną część"""
    manual_part = ProjectManualPart.query.get_or_404(part_id)
    
    if manual_part.status != 'submitted':
        flash('Ta część została już zatwierdzona lub odrzucona.', 'warning')
        return redirect(url_for('admin.pending_manual_parts'))
    
    manual_part.status = 'approved'
    db.session.commit()
    
    # Utwórz powiadomienie dla twórcy projektu
    project = Project.query.get(manual_part.project_id)
    notification = Notification(
        user_id=project.created_by,
        message=f'Część "{manual_part.part_name}" w projekcie "{project.name}" została zatwierdzona.'
    )
    db.session.add(notification)
    db.session.commit()
    
    flash('Część została zatwierdzona.', 'success')
    return redirect(url_for('admin.pending_manual_parts'))


@admin_bp.route('/reject-manual-part/<int:part_id>', methods=['POST'])
@login_required
@admin_required
def reject_manual_part(part_id):
    """Odrzuć ręczną część"""
    manual_part = ProjectManualPart.query.get_or_404(part_id)
    
    if manual_part.status != 'submitted':
        flash('Ta część została już zatwierdzona lub odrzucona.', 'warning')
        return redirect(url_for('admin.pending_manual_parts'))
    
    reason = request.form.get('reason', 'Nie podano powodu')
    
    manual_part.status = 'rejected'
    db.session.commit()
    
    # Utwórz powiadomienie dla twórcy projektu
    project = Project.query.get(manual_part.project_id)
    notification = Notification(
        user_id=project.created_by,
        message=f'Część "{manual_part.part_name}" w projekcie "{project.name}" została odrzucona. Powód: {reason}'
    )
    db.session.add(notification)
    db.session.commit()
    
    flash('Część została odrzucona.', 'success')
    return redirect(url_for('admin.pending_manual_parts'))


@admin_bp.route('/project/<int:project_id>/manual-costs', methods=['GET', 'POST'])
@login_required
@admin_required
def project_manual_costs(project_id):
    """Zarządzaj kosztami ręcznych części"""
    project = Project.query.get_or_404(project_id)
    manual_parts = ProjectManualPart.query.filter_by(project_id=project_id).all()
    
    if request.method == 'POST':
        # Aktualizuj ceny
        for part in manual_parts:
            price_field = f'price_{part.id}'
            if price_field in request.form:
                try:
                    price = float(request.form[price_field])
                    part.unit_price = price
                except ValueError:
                    pass
        
        # Aktualizuj wartość projektu
        if 'project_price' in request.form:
            try:
                project.project_value = float(request.form['project_price'])
                project.project_value_currency = 'PLN'
                project.project_value_set_by = current_user.id
                project.project_value_set_at = datetime.utcnow()
            except ValueError:
                pass
        
        db.session.commit()
        
        # Aktualizuj statystyki
        project.update_statistics()
        
        flash('Koszty zostały zaktualizowane.', 'success')
        return redirect(url_for('admin.project_manual_costs', project_id=project_id))
    
    # Oblicz całkowity koszt
    total_cost = sum(part.get_total_cost() for part in manual_parts if part.unit_price)
    project_price = float(project.project_value) if project.project_value else 0
    profit = project_price - total_cost if project_price else 0
    profit_margin = (profit / project_price * 100) if project_price > 0 else 0
    
    return render_template('admin/project_manual_costs.html',
                          title=f'Koszty ręcznych części - {project.name}',
                          project=project,
                          manual_parts=manual_parts,
                          total_cost=total_cost,
                          project_price=project_price,
                          profit=profit,
                          profit_margin=profit_margin)

@admin_bp.route('/users/new', methods=['GET', 'POST'])
@login_required
@admin_required
def user_create():
    form = UserForm()
    form.role.choices = [(r.id, r.name) for r in Role.query.all()]
    
    if form.validate_on_submit():
        user = User(
            username=form.username.data,
            email=form.email.data,
            role_id=form.role.data
        )
        user.password = form.password.data
        
        db.session.add(user)
        db.session.commit()
        
        flash(f'Użytkownik {user.username} został utworzony.', 'success')
        return redirect(url_for('admin.users_list'))
    
    return render_template('admin/user_form.html', title='Dodaj użytkownika', form=form)


@admin_bp.route('/users/edit/<int:id>', methods=['GET', 'POST'])
@login_required
@admin_required
def user_edit(id):
    user = User.query.get_or_404(id)
    form = UserForm(obj=user)
    form.role.choices = [(r.id, r.name) for r in Role.query.all()]
    
    if form.validate_on_submit():
        user.username = form.username.data
        user.email = form.email.data
        user.role_id = form.role.data
        
        if form.password.data:
            user.password = form.password.data
        
        db.session.commit()
        
        flash(f'Użytkownik {user.username} został zaktualizowany.', 'success')
        return redirect(url_for('admin.users_list'))
    
    return render_template('admin/user_form.html', title='Edytuj użytkownika', form=form, user=user)


@admin_bp.route('/users/delete/<int:id>', methods=['POST'])
@login_required
@admin_required
def user_delete(id):
    user = User.query.get_or_404(id)
    
    if user.id == current_user.id:
        flash('Nie możesz usunąć własnego konta.', 'danger')
        return redirect(url_for('admin.users_list'))
    
    db.session.delete(user)
    db.session.commit()
    
    flash(f'Użytkownik {user.username} został usunięty.', 'success')
    return redirect(url_for('admin.users_list'))


# Part category management routes
@admin_bp.route('/part-categories')
@login_required
@admin_required
def part_categories_list():
    categories = PartCategory.query.all()
    return render_template('admin/part_categories.html', title='Kategorie części', categories=categories)


@admin_bp.route('/part-categories/new', methods=['GET', 'POST'])
@login_required
@admin_required
def part_category_create():
    form = PartCategoryForm()
    
    if form.validate_on_submit():
        category = PartCategory(
            name=form.name.data
        )
        
        db.session.add(category)
        db.session.commit()
        
        flash(f'Kategoria {category.name} została utworzona.', 'success')
        return redirect(url_for('admin.part_categories_list'))
    
    return render_template('admin/part_category_form.html', title='Dodaj kategorię', form=form)


@admin_bp.route('/part-categories/delete/<int:id>', methods=['POST'])
@login_required
@admin_required
def part_category_delete(id):
    category = PartCategory.query.get_or_404(id)
    
    # Sprawdź, czy kategoria zawiera części
    if category.parts.count() > 0:
        flash('Nie można usunąć kategorii, która zawiera części.', 'danger')
        return redirect(url_for('admin.part_categories_list'))
    
    db.session.delete(category)
    db.session.commit()
    
    flash(f'Kategoria {category.name} została usunięta.', 'success')
    return redirect(url_for('admin.part_categories_list'))


# Parts management routes
@admin_bp.route('/parts')
@login_required
@admin_required
def parts_list():
    parts = Part.query.all()
    categories = PartCategory.query.all()
    suppliers = Supplier.query.all()
    return render_template('admin/parts.html', 
                           title='Zarządzanie częściami', 
                           parts=parts,
                           categories=categories,
                           suppliers=suppliers)


@admin_bp.route('/parts/new', methods=['GET', 'POST'])
@login_required
@admin_required
def part_create():
    form = PartForm()
    form.category_id.choices = [(c.id, c.name) for c in PartCategory.query.all()]
    
    if form.validate_on_submit():
        part = Part(
            name=form.name.data,
            category_id=form.category_id.data,
            supplier_id=form.supplier_id.data if form.supplier_id.data != 0 else None,  # ZMIANA: None jeśli wybrano "Bez dostawcy"
            description=form.description.data,
            #stock_quantity=form.stock_quantity.data
        )
        
        db.session.add(part)
        db.session.commit()
        
        flash(f'Część {part.name} została utworzona.', 'success')
        return redirect(url_for('admin.parts_list'))
    
    return render_template('admin/part_form.html', title='Dodaj część', form=form)


@admin_bp.route('/parts/edit/<int:id>', methods=['GET', 'POST'])
@login_required
@admin_required
def part_edit(id):
    part = Part.query.get_or_404(id)
    form = PartForm(obj=part)
    form.category_id.choices = [(c.id, c.name) for c in PartCategory.query.all()]
    
    if form.validate_on_submit():
        part.name = form.name.data
        part.category_id = form.category_id.data
        part.supplier_id = form.supplier_id.data if form.supplier_id.data != 0 else None  # ZMIANA: None jeśli wybrano "Bez dostawcy"
        part.description = form.description.data
        #part.stock_quantity = form.stock_quantity.data
        
        db.session.commit()
        
        flash(f'Część {part.name} została zaktualizowana.', 'success')
        return redirect(url_for('admin.parts_list'))
    
    # Set default value for supplier if None
    if not form.is_submitted() and part.supplier_id is None:
        form.supplier_id.data = 0
    
    return render_template('admin/part_form.html', title='Edytuj część', form=form, part=part)


@admin_bp.route('/parts/delete/<int:id>', methods=['POST'])
@login_required
@admin_required
def part_delete(id):
    part = Part.query.get_or_404(id)
    
    # Sprawdź czy część jest używana w modelach
    if part.model_parts.count() > 0:
        flash('Nie można usunąć części, która jest używana w modelach krzeseł.', 'danger')
        return redirect(url_for('admin.parts_list'))
    
    # Sprawdź czy część jest używana w projektach
    if part.project_parts.count() > 0:
        flash('Nie można usunąć części, która jest używana w projektach.', 'danger')
        return redirect(url_for('admin.parts_list'))
    
    db.session.delete(part)
    db.session.commit()
    
    flash(f'Część {part.name} została usunięta.', 'success')
    return redirect(url_for('admin.parts_list'))


# Chair models management
@admin_bp.route('/chair-models')
@login_required
@admin_required
def chair_models_list():
    models = ChairModel.query.all()
    return render_template('admin/chair_models.html', title='Modele krzeseł', chair_models=models)


@admin_bp.route('/chair-models/new', methods=['GET', 'POST'])
@login_required
@admin_required
def chair_model_create():
    form = ChairModelForm()
    
    if form.validate_on_submit():
        model = ChairModel(
            name=form.name.data,
            description=form.description.data
        )
        
        # Handle image upload - POPRAWIONA SEKCJA
        if form.image.data:
            filename = secure_filename(form.image.data.filename)
            # Dodaj timestamp do nazwy pliku dla unikalności
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            name, ext = os.path.splitext(filename)
            filename = f"{name}_{timestamp}{ext}"
            
            # Upewnij się, że folder istnieje
            upload_folder = current_app.config.get('MODEL_IMAGES_FOLDER', 'static/uploads/models')
            full_upload_folder = os.path.join(current_app.root_path, upload_folder)
            os.makedirs(full_upload_folder, exist_ok=True)
            
            # Zapisz plik
            image_path = os.path.join(full_upload_folder, filename)
            form.image.data.save(image_path)
            model.image_path = filename
        
        db.session.add(model)
        db.session.commit()
        
        flash(f'Model krzesła {model.name} został utworzony.', 'success')
        return redirect(url_for('admin.chair_models_list'))
    
    return render_template('admin/chair_model_form.html', title='Dodaj model krzesła', form=form)


@admin_bp.route('/chair-models/edit/<int:id>', methods=['GET', 'POST'])
@login_required
@admin_required
def chair_model_edit(id):
    model = ChairModel.query.get_or_404(id)
    form = ChairModelForm(obj=model)
    
    if form.validate_on_submit():
        model.name = form.name.data
        model.description = form.description.data
        
        # Handle image upload - POPRAWIONA SEKCJA
        if form.image.data:
            filename = secure_filename(form.image.data.filename)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            name, ext = os.path.splitext(filename)
            filename = f"{name}_{timestamp}{ext}"
            
            upload_folder = current_app.config.get('MODEL_IMAGES_FOLDER', 'static/uploads/models')
            full_upload_folder = os.path.join(current_app.root_path, upload_folder)
            os.makedirs(full_upload_folder, exist_ok=True)
            
            # Usuń stary plik jeśli istnieje
            if model.image_path:
                old_path = os.path.join(full_upload_folder, model.image_path)
                if os.path.exists(old_path):
                    os.remove(old_path)
            
            image_path = os.path.join(full_upload_folder, filename)
            form.image.data.save(image_path)
            model.image_path = filename
        
        db.session.commit()
        
        flash(f'Model krzesła {model.name} został zaktualizowany.', 'success')
        return redirect(url_for('admin.chair_models_list'))
    
    return render_template('admin/chair_model_form.html', title='Edytuj model krzesła', form=form, model=model)


@admin_bp.route('/chair-models/view/<int:id>')
@login_required
@admin_required
def chair_model_view(id):
    model = ChairModel.query.get_or_404(id)
    return render_template('admin/chair_model_view.html', title='Podgląd modelu', model=model)


@admin_bp.route('/chair-models/parts/<int:id>', methods=['GET', 'POST'])
@login_required
@admin_required
def chair_model_parts(id):
    model = ChairModel.query.get_or_404(id)
    form = ModelPartForm()
    form.part_id.choices = [(p.id, p.name) for p in Part.query.all()]
    
    if form.validate_on_submit():
        # Sprawdź, czy ta część już istnieje w modelu
        existing_part = ModelPart.query.filter_by(
            model_id=model.id,
            part_id=form.part_id.data
        ).first()
        
        if existing_part:
            flash('Ta część już istnieje w tym modelu.', 'warning')
        else:
            model_part = ModelPart(
                model_id=model.id,
                part_id=form.part_id.data,
                quantity_per_chair=form.quantity_per_chair.data,
                is_seat=form.is_seat.data,
                is_backrest=form.is_backrest.data,
                is_leg=form.is_leg.data
            )
            
            db.session.add(model_part)
            db.session.commit()
            
            flash('Część została dodana do modelu.', 'success')
        
        return redirect(url_for('admin.chair_model_parts', id=model.id))
    
    return render_template('admin/chair_model_parts.html', 
                          title='Zarządzanie częściami', 
                          model=model,
                          form=form)


@admin_bp.route('/chair-models/<int:model_id>/parts/<int:part_id>/update', methods=['POST'])
@login_required
@admin_required
def chair_model_part_update(model_id, part_id):
    model_part = ModelPart.query.filter_by(model_id=model_id, part_id=part_id).first_or_404()
    
    model_part.quantity_per_chair = int(request.form.get('quantity_per_chair', 1))
    model_part.is_seat = 'is_seat' in request.form
    model_part.is_backrest = 'is_backrest' in request.form
    model_part.is_leg = 'is_leg' in request.form
    
    db.session.commit()
    
    flash('Część została zaktualizowana.', 'success')
    return redirect(url_for('admin.chair_model_parts', id=model_id))


@admin_bp.route('/chair-models/<int:model_id>/parts/<int:part_id>/delete', methods=['POST'])
@login_required
@admin_required
def chair_model_part_delete(model_id, part_id):
    model_part = ModelPart.query.filter_by(model_id=model_id, part_id=part_id).first_or_404()
    
    db.session.delete(model_part)
    db.session.commit()
    
    flash('Część została usunięta z modelu.', 'success')
    return redirect(url_for('admin.chair_model_parts', id=model_id))


@admin_bp.route('/chair-models/delete/<int:id>', methods=['POST'])
@login_required
@admin_required
def chair_model_delete(id):
    model = ChairModel.query.get_or_404(id)
    
    # Sprawdź czy model jest używany w projektach
    if model.projects.count() > 0:
        flash('Nie można usunąć modelu, który jest używany w projektach.', 'danger')
        return redirect(url_for('admin.chair_models_list'))
    
    # Usuń wszystkie powiązane części modelu
    for model_part in model.parts:
        db.session.delete(model_part)
    
    db.session.delete(model)
    db.session.commit()
    
    flash(f'Model krzesła {model.name} został usunięty.', 'success')
    return redirect(url_for('admin.chair_models_list'))


# Project approval - POPRAWIONE
@admin_bp.route('/projects/pending')
@login_required
@admin_required
def pending_projects():
    projects = Project.query.filter_by(status='submitted').all()
    return render_template('admin/pending_projects.html', title='Oczekujące projekty', projects=projects)





# Part approval routes - POPRAWIONE
@admin_bp.route('/pending_parts')
@login_required
@admin_required
def pending_parts():
    # Get all parts with 'submitted' status
    project_parts = ProjectPart.query.filter_by(status='submitted').all()
    
    # Group by project for better organization
    projects_with_pending_parts = {}
    for project_part in project_parts:
        project_id = project_part.project_id
        if project_id not in projects_with_pending_parts:
            projects_with_pending_parts[project_id] = {
                'project': Project.query.get(project_id),
                'parts': []
            }
        projects_with_pending_parts[project_id]['parts'].append(project_part)
    
    return render_template('admin/pending_parts.html', 
                          title='Oczekujące części',
                          projects_with_pending_parts=projects_with_pending_parts)


@admin_bp.route('/approve_part/<int:project_id>/<int:part_id>', methods=['POST'])
@login_required
@admin_required
def approve_part(project_id, part_id):
    project_part = ProjectPart.query.filter_by(project_id=project_id, part_id=part_id).first_or_404()
    
    if project_part.status != 'submitted':
        flash('Ta część została już zatwierdzona lub odrzucona.', 'warning')
        return redirect(url_for('admin.pending_parts'))
    
    project_part.status = 'approved'
    db.session.commit()
    
    # Create notification for project creator
    project = Project.query.get(project_id)
    notification = Notification(
        user_id=project.created_by,
        message=f'Część "{project_part.part.name}" w projekcie "{project.name}" została zatwierdzona.'
    )
    db.session.add(notification)
    db.session.commit()
    
    flash('Część została zatwierdzona.', 'success')
    return redirect(url_for('admin.pending_parts'))


@admin_bp.route('/reject_part/<int:project_id>/<int:part_id>', methods=['POST'])
@login_required
@admin_required
def reject_part(project_id, part_id):
    project_part = ProjectPart.query.filter_by(project_id=project_id, part_id=part_id).first_or_404()
    
    if project_part.status != 'submitted':
        flash('Ta część została już zatwierdzona lub odrzucona.', 'warning')
        return redirect(url_for('admin.pending_parts'))
    
    reason = request.form.get('reason', 'Nie podano powodu')
    
    project_part.status = 'rejected'
    db.session.commit()
    
    # Create notification for project creator
    project = Project.query.get(project_id)
    notification = Notification(
        user_id=project.created_by,
        message=f'Część "{project_part.part.name}" w projekcie "{project.name}" została odrzucona. Powód: {reason}'
    )
    db.session.add(notification)
    db.session.commit()
    
    flash('Część została odrzucona.', 'success')
    return redirect(url_for('admin.pending_parts'))


# Suppliers management routes
@admin_bp.route('/suppliers')
@login_required
@admin_required
def suppliers_list():
    suppliers = Supplier.query.all()
    return render_template('admin/suppliers.html', title='Dostawcy', suppliers=suppliers)


@admin_bp.route('/suppliers/new', methods=['GET', 'POST'])
@login_required
@admin_required
def supplier_create():
    form = SupplierForm()
    
    if form.validate_on_submit():
        supplier = Supplier(
            name=form.name.data,
            email=form.email.data,
            phone=form.phone.data,
            contact_person=form.contact_person.data,
            notes=form.notes.data  # NOWE
        )
        
        db.session.add(supplier)
        db.session.commit()
        
        flash(f'Dostawca {supplier.name} został utworzony.', 'success')
        return redirect(url_for('admin.suppliers_list'))
    
    return render_template('admin/supplier_form.html', title='Dodaj dostawcę', form=form)


@admin_bp.route('/suppliers/edit/<int:id>', methods=['GET', 'POST'])
@login_required
@admin_required
def supplier_edit(id):
    supplier = Supplier.query.get_or_404(id)
    form = SupplierForm(obj=supplier)
    
    if form.validate_on_submit():
        supplier.name = form.name.data
        supplier.email = form.email.data
        supplier.phone = form.phone.data
        supplier.contact_person = form.contact_person.data
        supplier.notes = form.notes.data  # NOWE
        
        db.session.commit()
        
        flash(f'Dostawca {supplier.name} został zaktualizowany.', 'success')
        return redirect(url_for('admin.suppliers_list'))
    
    return render_template('admin/supplier_form.html', title='Edytuj dostawcę', form=form, supplier=supplier)


@admin_bp.route('/suppliers/delete/<int:id>', methods=['POST'])
@login_required
@admin_required
def supplier_delete(id):
    supplier = Supplier.query.get_or_404(id)
    
    # Sprawdź, czy dostawca ma przypisane części
    has_parts = supplier.parts.count() > 0
    if has_parts:
        flash('Nie można usunąć dostawcy, który ma przypisane części.', 'danger')
        return redirect(url_for('admin.suppliers_list'))
    
    db.session.delete(supplier)
    db.session.commit()
    
    flash(f'Dostawca {supplier.name} został usunięty.', 'success')
    return redirect(url_for('admin.suppliers_list'))

@admin_bp.route('/project/<int:project_id>/costs', methods=['GET', 'POST'])
@login_required
@admin_required
def project_costs(project_id):
    """Manage costs for all parts in a project"""
    project = Project.query.get_or_404(project_id)
    
    # Create form
    form = ProjectCostForm()
    
    if request.method == 'GET':
        # Clear any existing entries
        while len(form.parts) > 0:
            form.parts.pop_entry()
        
        # Set project value if exists
        if project.project_value:
            form.project_price.data = float(project.project_value)
            
        # Populate form with existing data
        for project_part in project.parts:
            # Create a new entry in the FieldList
            part_form_entry = form.parts.append_entry()
            
            # Set the data for this entry
            part_form_entry.part_id.data = project_part.part_id
            part_form_entry.part_name.data = project_part.part.name
            part_form_entry.required_quantity.data = project_part.required_quantity
            
            # Get price from ProjectPartPrice table
            price = project_part.get_price()
            if price:
                # Calculate total cost (price * quantity)
                total_cost = price * project_part.required_quantity
                part_form_entry.cost.data = float(total_cost)  # Convert to float for form field
    
    if form.validate_on_submit():
        # Update project value
        if form.project_price.data is not None:
            project.project_value = float(form.project_price.data)
            project.project_value_currency = 'PLN'
            project.project_value_set_by = current_user.id
            project.project_value_set_at = datetime.utcnow()
        
        # Update costs for all parts
        for part_form in form.parts:
            if part_form.cost.data is not None:
                # Calculate unit price
                unit_price = float(part_form.cost.data) / part_form.required_quantity.data if part_form.required_quantity.data > 0 else 0
                
                # Check if price entry exists
                price_entry = ProjectPartPrice.query.filter_by(
                    project_id=project_id,
                    part_id=part_form.part_id.data
                ).first()
                
                if price_entry:
                    # Update existing entry
                    price_entry.price = unit_price
                    price_entry.updated_at = datetime.utcnow()
                    price_entry.created_by = current_user.id
                else:
                    # Create new entry
                    price_entry = ProjectPartPrice(
                        project_id=project_id,
                        part_id=part_form.part_id.data,
                        price=unit_price,
                        currency='PLN',
                        created_by=current_user.id
                    )
                    db.session.add(price_entry)
        
        db.session.commit()
        
        # Update project statistics
        project.update_statistics()
        
        flash('Koszty zostały zaktualizowane.', 'success')
        return redirect(url_for('admin.project_costs', project_id=project_id))
    
    # Calculate profit margin if both costs exist
    total_cost = project.calculate_total_cost() if hasattr(project, 'calculate_total_cost') else 0
    project_price = float(project.project_value) if project.project_value else 0
    profit = project_price - total_cost if project_price and total_cost else 0
    profit_margin = (profit / project_price * 100) if project_price > 0 else 0
    
    return render_template('admin/project_costs.html',
                          title=f'Koszty projektu - {project.name}',
                          project=project,
                          form=form,
                          total_cost=total_cost,
                          project_price=project_price,
                          profit=profit,
                          profit_margin=profit_margin)


@admin_bp.route('/project/<int:project_id>/part/<int:part_id>/cost', methods=['GET', 'POST'])
@login_required
@admin_required
def update_part_cost(project_id, part_id):
    """Update cost for a single part in a project"""
    project_part = ProjectPart.query.filter_by(
        project_id=project_id,
        part_id=part_id
    ).first_or_404()
    
    form = SinglePartCostForm()
    
    if form.validate_on_submit():
        # Calculate unit price
        unit_price = float(form.cost.data) / project_part.required_quantity if project_part.required_quantity > 0 else 0
        
        # Check if price entry exists
        price_entry = ProjectPartPrice.query.filter_by(
            project_id=project_id,
            part_id=part_id
        ).first()
        
        if price_entry:
            # Update existing entry
            price_entry.price = unit_price
            price_entry.updated_at = datetime.utcnow()
            price_entry.created_by = current_user.id
        else:
            # Create new entry
            price_entry = ProjectPartPrice(
                project_id=project_id,
                part_id=part_id,
                price=unit_price,
                currency='PLN',
                created_by=current_user.id
            )
            db.session.add(price_entry)
        
        db.session.commit()
        
        # Update project statistics
        project_part.project.update_statistics()
        
        flash(f'Koszt części {project_part.part.name} został zaktualizowany.', 'success')
        return redirect(url_for('production.card', project_id=project_id))
    
    # Populate form with current cost
    current_price = project_part.get_price()
    if current_price:
        form.cost.data = Decimal(str(current_price * project_part.required_quantity))
    
    return render_template('admin/update_part_cost.html',
                          title='Aktualizuj koszt części',
                          project_part=project_part,
                          form=form)


@admin_bp.route('/project/<int:project_id>/costs/quick-update', methods=['POST'])
@login_required
@admin_required
def quick_update_cost(project_id):
    """AJAX endpoint for quick cost updates"""
    try:
        # Check if request is JSON
        if not request.is_json:
            return jsonify({'success': False, 'error': 'Invalid request format'}), 400
        
        data = request.get_json()
        part_id = data.get('part_id')
        cost = data.get('cost')
        
        if part_id is None:
            return jsonify({'success': False, 'error': 'Part ID is required'}), 400
        
        # Convert part_id to integer
        try:
            part_id = int(part_id)
        except ValueError:
            return jsonify({'success': False, 'error': 'Invalid part ID'}), 400
        
        project_part = ProjectPart.query.filter_by(
            project_id=project_id,
            part_id=part_id
        ).first()
        
        if not project_part:
            return jsonify({'success': False, 'error': 'Part not found in project'}), 404
        
        if cost is not None and cost != '':
            try:
                # Convert cost to float
                cost = float(cost)
                
                # Calculate unit price
                unit_price = cost / project_part.required_quantity if project_part.required_quantity > 0 else 0
                
                # Check if price entry exists
                price_entry = ProjectPartPrice.query.filter_by(
                    project_id=project_id,
                    part_id=part_id
                ).first()
                
                if price_entry:
                    price_entry.price = unit_price
                    price_entry.updated_at = datetime.utcnow()
                    price_entry.created_by = current_user.id
                else:
                    price_entry = ProjectPartPrice(
                        project_id=project_id,
                        part_id=part_id,
                        price=unit_price,
                        currency='PLN',
                        created_by=current_user.id
                    )
                    db.session.add(price_entry)
            except ValueError:
                return jsonify({'success': False, 'error': 'Invalid cost value'}), 400
        else:
            # Remove price entry if cost is cleared
            ProjectPartPrice.query.filter_by(
                project_id=project_id,
                part_id=part_id
            ).delete()
            unit_price = 0
        
        db.session.commit()
        
        # Update project statistics
        project_part.project.update_statistics()
        
        # Get updated total cost
        total_cost = project_part.project.calculate_total_cost()
        
        return jsonify({
            'success': True,
            'unit_cost': float(unit_price),
            'total_cost': float(total_cost)
        })
        
    except Exception as e:
        # Log the error
        current_app.logger.error(f"Error in quick_update_cost: {str(e)}")
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Internal server error'}), 500


@admin_bp.route('/costs/summary')
@login_required
@admin_required
def costs_summary():
    """View summary of costs across all projects"""
    projects = Project.query.filter_by(status='approved').all()
    
    # Calculate statistics
    total_costs = 0
    total_revenue = 0
    total_profit = 0
    projects_with_costs = []
    
    for project in projects:
        # Ensure statistics are up to date
        project.update_statistics()
        
        # Calculate costs
        project_total_cost = 0
        if project.statistics and project.statistics.total_cost:
            project_total_cost = project.statistics.total_cost
            total_costs += project_total_cost
            projects_with_costs.append(project)
        
        # Calculate revenue from project_value field
        if project.project_value:
            total_revenue += project.project_value
            
        # Calculate profit
        if project.project_value and project_total_cost:
            total_profit += (project.project_value - project_total_cost)
    
    return render_template('admin/costs_summary.html',
                          title='Podsumowanie kosztów i przychodów',
                          projects=projects,
                          total_costs=total_costs,
                          total_revenue=total_revenue,
                          total_profit=total_profit,
                          projects_with_costs=len(projects_with_costs),
                          total_projects=len(projects))


@admin_bp.route('/projects/financial-report')
@login_required
@admin_required
def financial_report():
    """Comprehensive financial report for all projects"""
    # Get all projects with costs
    projects = Project.query.filter(Project.project_value.isnot(None)).all()
    
    # Prepare data for report
    projects_data = []
    total_value = 0
    total_costs = 0
    total_profit = 0
    
    for project in projects:
        project_cost = project.calculate_total_cost() if hasattr(project, 'calculate_total_cost') else 0
        project_value = float(project.project_value) if project.project_value else 0
        profit = project_value - project_cost
        margin = (profit / project_value * 100) if project_value > 0 else 0
        
        projects_data.append({
            'project': project,
            'total_cost': project_cost,
            'profit': profit,
            'profit_margin': margin,
            'value_per_unit': project_value / project.quantity if project.quantity > 0 else 0,
            'cost_per_unit': project_cost / project.quantity if project.quantity > 0 else 0
        })
        
        total_value += project_value
        total_costs += project_cost
        total_profit += profit
    
    avg_margin = (total_profit / total_value * 100) if total_value > 0 else 0
    
    return render_template('admin/financial_report.html',
                          title='Raport rentowności projektów',
                          projects_data=projects_data,
                          total_value=total_value,
                          total_costs=total_costs,
                          total_profit=total_profit,
                          avg_margin=avg_margin)


@admin_bp.route('/project/<int:project_id>/financial-analysis')
@login_required
@admin_required
def project_financial_analysis(project_id):
    """Detailed financial analysis for a single project"""
    project = Project.query.get_or_404(project_id)
    
    # Get all parts with prices
    parts_analysis = []
    total_parts_cost = 0
    
    for project_part in project.parts:
        price = project_part.get_price()
        total_cost = price * project_part.required_quantity if price else 0
        total_parts_cost += total_cost
        
        parts_analysis.append({
            'part': project_part.part,
            'quantity': project_part.required_quantity,
            'unit_price': price or 0,
            'total_cost': total_cost,
            'percentage': 0  # Will calculate after totaling
        })
    
    # Calculate percentages
    for part_data in parts_analysis:
        if total_parts_cost > 0:
            part_data['percentage'] = (part_data['total_cost'] / total_parts_cost) * 100
    
    # Sort by cost descending
    parts_analysis.sort(key=lambda x: x['total_cost'], reverse=True)
    
    # Calculate margins
    project_value = float(project.project_value) if project.project_value else 0
    profit = project_value - total_parts_cost
    profit_margin = (profit / project_value * 100) if project_value > 0 else 0
    
    return render_template('admin/project_financial_analysis.html',
                          title=f'Analiza finansowa - {project.name}',
                          project=project,
                          parts_analysis=parts_analysis,
                          total_parts_cost=total_parts_cost,
                          project_value=project_value,
                          profit=profit,
                          profit_margin=profit_margin)
    
@admin_bp.route('/project/<int:project_id>/configure', methods=['GET', 'POST'])
@login_required
@admin_required
def configure_project(project_id):
    """Konfiguracja szczegółowa projektu przez administratora"""
    project = Project.query.get_or_404(project_id)
    
    # Sprawdź czy projekt ma już konfigurację
    configuration = project.configuration
    
    # Utwórz formularz
    form = ProjectConfigurationForm(obj=configuration)
    
    if form.validate_on_submit():
        if not configuration:
            # Utwórz nową konfigurację
            configuration = ProjectConfiguration(project_id=project.id)
            db.session.add(configuration)
        
        # Aktualizuj dane konfiguracji
        form.populate_obj(configuration)
        
        db.session.commit()
        
        flash('Konfiguracja projektu została zapisana.', 'success')
        
        # Jeśli projekt był złożony, administrator może go teraz zatwierdzić
        if project.status == 'submitted':
            return redirect(url_for('admin.approve_project_page', id=project.id))
        else:
            return redirect(url_for('project.details', id=project.id))
    
    return render_template('admin/project_configuration.html',
                          title=f'Konfiguracja projektu - {project.name}',
                          project=project,
                          form=form,
                          configuration=configuration)


@admin_bp.route('/project/<int:id>/approve-page')
@login_required
@admin_required
def approve_project_page(id):
    """Strona zatwierdzania projektu z podglądem konfiguracji"""
    project = Project.query.get_or_404(id)
    
    if project.status != 'submitted':
        flash('Ten projekt został już przetworzony.', 'warning')
        return redirect(url_for('admin.pending_projects'))
    
    # Sprawdź czy projekt ma konfigurację
    if not project.configuration:
        flash('Projekt musi mieć najpierw utworzoną konfigurację.', 'warning')
        return redirect(url_for('admin.configure_project', project_id=id))
    
    return render_template('admin/approve_project.html',
                          title='Zatwierdzanie projektu',
                          project=project)




@admin_bp.route('/projects/approve/<int:id>', methods=['POST'])
@login_required
@admin_required
def approve_project(id):
    """Zatwierdź projekt - zaktualizowana funkcja"""
    project = Project.query.get_or_404(id)
    
    if project.status != 'submitted':
        flash('Ten projekt został już przetworzony.', 'warning')
        return redirect(url_for('admin.pending_projects'))
    
    # Sprawdź czy projekt ma konfigurację (powinna być utworzona przy tworzeniu projektu)
    if not project.configuration:
        flash('Błąd: Projekt nie ma konfiguracji. Skontaktuj się z administratorem systemu.', 'danger')
        return redirect(url_for('admin.pending_projects'))
    
    # Administrator może dodać części przed zatwierdzeniem
    # ale nie jest to wymagane - może to zrobić później
    
    project.status = 'approved'
    project.approved_by = current_user.id
    project.approved_at = datetime.utcnow()
    
    # Aktualizuj status dla wszystkich części projektu (jeśli są)
    for project_part in project.parts:
        if project_part.status == 'pending':  # Tylko części ze statusem pending
            project_part.status = 'approved'
    
    db.session.commit()
    
    # Utwórz powiadomienie dla twórcy projektu
    notification = Notification(
        user_id=project.created_by,
        message=f'Twój projekt "{project.name}" został zatwierdzony i jest gotowy do produkcji.'
    )
    db.session.add(notification)
    db.session.commit()
    
    flash(f'Projekt {project.name} został zatwierdzony.', 'success')
    
    # Przekieruj do karty produkcji, gdzie administrator może dodać części
    return redirect(url_for('production.card', project_id=id))


@admin_bp.route('/projects/reject/<int:id>', methods=['POST'])
@login_required
@admin_required
def reject_project(id):
    """Odrzuć projekt - zaktualizowana funkcja"""
    project = Project.query.get_or_404(id)
    
    if project.status != 'submitted':
        flash('Ten projekt został już przetworzony.', 'warning')
        return redirect(url_for('admin.pending_projects'))
    
    reason = request.form.get('reason', 'Nie podano powodu')
    
    project.status = 'rejected'
    project.rejected_by = current_user.id
    project.rejected_at = datetime.utcnow()
    project.rejection_reason = reason
    
    db.session.commit()
    
    # Utwórz powiadomienie dla twórcy projektu
    notification = Notification(
        user_id=project.created_by,
        message=f'Twój projekt "{project.name}" został odrzucony. Powód: {reason}'
    )
    db.session.add(notification)
    db.session.commit()
    
    flash(f'Projekt {project.name} został odrzucony.', 'success')
    return redirect(url_for('admin.pending_projects'))




@admin_bp.route('/invoices')
@login_required
@admin_required
def invoices():
    """Przekierowanie do panelu faktur"""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    # Buduj zapytanie
    query = Invoice.query
    
    # Filtry
    project_id = request.args.get('project_id', type=int)
    if project_id:
        query = query.filter_by(project_id=project_id)
    
    status = request.args.get('status')
    if status:
        query = query.filter_by(status=status)
    
    date_from = request.args.get('date_from')
    if date_from:
        query = query.filter(Invoice.invoice_date >= datetime.strptime(date_from, '%Y-%m-%d').date())
    
    date_to = request.args.get('date_to')
    if date_to:
        query = query.filter(Invoice.invoice_date <= datetime.strptime(date_to, '%Y-%m-%d').date())
    
    # Sortowanie
    query = query.order_by(Invoice.created_at.desc())
    
    # Paginacja
    invoices = query.paginate(page=page, per_page=per_page, error_out=False)
    
    # Statystyki
    stats = {
        'total_invoices': Invoice.query.count(),
        'pending_verification': Invoice.query.filter_by(status='draft').count(),
        'total_costs': db.session.query(db.func.sum(Invoice.total_amount)).scalar() or 0,
        'unpaid_amount': db.session.query(db.func.sum(Invoice.total_amount)).filter(
            Invoice.status != 'paid'
        ).scalar() or 0
    }
    
    # Dane do filtrów
    projects = Project.query.filter_by(is_archived=False).order_by(Project.name).all()
    suppliers = Supplier.query.order_by(Supplier.name).all()
    active_projects = Project.query.filter(
        Project.status.in_(['approved', 'in_progress'])
    ).order_by(Project.name).all()
    
    return render_template('admin/invoices/dashboard.html',
                         invoices=invoices,
                         stats=stats,
                         projects=projects,
                         suppliers=suppliers,
                         active_projects=active_projects)

@admin_bp.route('/invoices/<int:id>')
@login_required
@admin_required
def invoice_details(id):
    """Szczegóły faktury"""
    invoice = Invoice.query.get_or_404(id)
    
    # Pobierz części projektu do powiązania
    project_parts = []
    
    # Standardowe części
    for part in invoice.project.parts:
        if part.status in ['ordered', 'received']:
            project_parts.append(part)
    
    # Części ręczne
    for part in invoice.project.manual_parts:
        if part.status in ['ordered', 'received']:
            project_parts.append(part)
    
    # Dostępne części do dodania
    available_parts = project_parts
    
    return render_template('admin/invoices/details.html',
                         invoice=invoice,
                         project_parts=project_parts,
                         available_parts=available_parts)

@admin_bp.route('/invoices/scanner')
@login_required
@admin_required
def invoice_scanner():
    """Strona skanera mobilnego"""
    projects = Project.query.filter(
        Project.status.in_(['approved', 'in_progress'])
    ).order_by(Project.name).all()
    
    return render_template('admin/invoices/scanner.html', projects=projects)

@admin_bp.route('/invoices/upload', methods=['POST'])
@login_required
@admin_required
def upload_invoice():
    """Upload nowej faktury"""
    project_id = request.form.get('project_id', type=int)
    invoice_number = request.form.get('invoice_number')
    invoice_date = request.form.get('invoice_date')
    supplier_id = request.form.get('supplier_id', type=int)
    
    if not all([project_id, invoice_number, invoice_date]):
        flash('Wypełnij wszystkie wymagane pola', 'error')
        return redirect(url_for('admin.invoices'))
    
    # Sprawdź czy numer faktury jest unikalny
    if Invoice.query.filter_by(invoice_number=invoice_number).first():
        flash('Faktura o tym numerze już istnieje', 'error')
        return redirect(url_for('admin.invoices'))
    
    # Utwórz fakturę
    invoice = Invoice(
        invoice_number=invoice_number,
        project_id=project_id,
        supplier_id=supplier_id,
        invoice_date=datetime.strptime(invoice_date, '%Y-%m-%d').date(),
        status='draft',
        created_by_id=current_user.id
    )
    
    # Obsługa pliku
    if 'invoice_file' in request.files:
        file = request.files['invoice_file']
        if file and file.filename:
            # Zapisz plik
            filename = secure_filename(file.filename)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            
            # Pobierz kod projektu
            project = Project.query.get(project_id)
            project_code = project.project_code if hasattr(project, 'project_code') else f'P{project_id}'
            
            filename = f"{timestamp}_{project_code}_{filename}"
            
            upload_dir = os.path.join('static', 'uploads', 'invoices')
            os.makedirs(upload_dir, exist_ok=True)
            
            filepath = os.path.join(upload_dir, filename)
            file.save(filepath)
            
            invoice.scan_path = f"uploads/invoices/{filename}"
    
    db.session.add(invoice)
    db.session.commit()
    
    # Przelicz sumy
    invoice.calculate_totals()
    db.session.commit()
    
    flash('Faktura została dodana', 'success')
    return redirect(url_for('admin.invoice_details', id=invoice.id))

@admin_bp.route('/projects/<int:project_id>/financials')
@login_required
@admin_required
def project_financials(project_id):
    """Widok finansów projektu"""
    project = Project.query.get_or_404(project_id)
    
    # Znajdź lub utwórz finansę
    financials = ProjectFinancials.query.filter_by(project_id=project_id).first()
    if not financials:
        financials = ProjectFinancials(project_id=project_id)
        db.session.add(financials)
        db.session.commit()
    
    # Pobierz faktury
    invoices = Invoice.query.filter_by(project_id=project_id).order_by(Invoice.invoice_date.desc()).all()
    
    # Oblicz sumy
    invoices_sum_net = sum(inv.net_amount for inv in invoices)
    invoices_sum_total = sum(inv.total_amount for inv in invoices)
    
    # Ostrzeżenia
    warnings = []
    if not hasattr(project, 'sell_price') or not project.sell_price:
        warnings.append('Nie ustawiono ceny sprzedaży dla projektu')
    if financials.profit_margin < 10:
        warnings.append('Marża poniżej 10% - rozważ zwiększenie ceny')
    if financials.pending_amount > financials.total_costs * 0.5:
        warnings.append('Ponad 50% faktur niezapłaconych')
    
    # Próg rentowności
    break_even_quantity = 0
    if financials.unit_price > 0:
        unit_cost = financials.total_costs / project.quantity if project.quantity > 0 else 0
        if financials.unit_price > unit_cost:
            break_even_quantity = int(financials.total_costs / (financials.unit_price - unit_cost))
    
    return render_template('admin/projects/financials.html',
                         project=project,
                         financials=financials,
                         invoices=invoices,
                         invoices_sum_net=invoices_sum_net,
                         invoices_sum_total=invoices_sum_total,
                         warnings=warnings,
                         break_even_quantity=break_even_quantity)

# Aktualizacja głównego dashboard - dodaj to do funkcji dashboard()
def get_dashboard_data():
    """Pobierz dane do dashboard"""
    # ... istniejący kod ...
    
    # Dodaj dane faktur
    invoices_count = Invoice.query.count()
    pending_invoices = Invoice.query.filter_by(status='draft').count()
    total_invoice_costs = db.session.query(db.func.sum(Invoice.total_amount)).scalar() or 0
    unpaid_invoices = db.session.query(db.func.sum(Invoice.total_amount)).filter(
        Invoice.status != 'paid'
    ).scalar() or 0
    
    # Ostatnie faktury
    recent_invoices = Invoice.query.order_by(Invoice.created_at.desc()).limit(5).all()
    
    return {
        # ... istniejące dane ...
        'invoices_count': invoices_count,
        'pending_invoices': pending_invoices,
        'total_invoice_costs': total_invoice_costs,
        'unpaid_invoices': unpaid_invoices,
        'recent_invoices': recent_invoices
    }
















@admin_bp.route('/pending-parts-orders')
@login_required
def pending_parts_orders():
    """Lista zamówień części do zatwierdzenia"""
    if not current_user.is_administrator():
        flash('Brak dostępu do tej strony.', 'danger')
        return redirect(url_for('main.index'))
    
    # Pobierz oczekujące zamówienia
    pending_orders = PartsOrder.query.filter_by(status='pending').order_by(
        PartsOrder.created_at.desc()
    ).all()
    
    # Dla każdego zamówienia dodaj szczegóły
    for order in pending_orders:
        # Grupuj części według typu
        order.standard_parts = []
        order.manual_parts = []
        
        for item in order.items:
            if item.part_type == 'standard':
                part = ProjectPart.query.get(item.part_id)
                if part:
                    order.standard_parts.append({
                        'item': item,
                        'part': part,
                        'category': part.part.category.name if part.part.category else 'Bez kategorii'
                    })
            else:  # manual
                part = ProjectManualPart.query.get(item.part_id)
                if part:
                    order.manual_parts.append({
                        'item': item,
                        'part': part,
                        'category': part.category or 'Bez kategorii'
                    })
    
    return render_template('admin/pending_parts_orders.html',
                          title='Zamówienia do zatwierdzenia',
                          pending_orders=pending_orders)


@admin_bp.route('/approve-parts-order/<int:order_id>', methods=['POST'])
@login_required
def approve_parts_order(order_id):
    """Zatwierdź zamówienie części"""
    if not current_user.is_administrator():
        flash('Brak dostępu.', 'danger')
        return redirect(url_for('main.index'))
    
    order = PartsOrder.query.get_or_404(order_id)
    admin_notes = request.form.get('admin_notes', '')
    
    try:
        # Aktualizuj status zamówienia
        order.status = 'approved'
        order.approved_by = current_user.id
        order.approved_at = datetime.utcnow()
        
        # Jeśli są uwagi administratora, dodaj je
        if admin_notes:
            if order.notes:
                order.notes += f"\n\n[Admin]: {admin_notes}"
            else:
                order.notes = f"[Admin]: {admin_notes}"
        
        # Aktualizuj części w projekcie
        for item in order.items:
            if item.part_type == 'manual':
                part = ProjectManualPart.query.get(item.part_id)
                if part:
                    part.status = 'ordered'
                    part.ordered_quantity = item.quantity_ordered
                    part.order_date = datetime.utcnow()
            else:
                part = ProjectPart.query.get(item.part_id)
                if part:
                    part.status = 'ordered'
                    part.ordered_quantity = item.quantity_ordered
                    part.order_date = datetime.utcnow()
        
        # Powiadom osobę zamawiającą
        notification = Notification(
            user_id=order.created_by,
            message=f'Twoje zamówienie części dla projektu "{order.project.name}" zostało zatwierdzone przez {current_user.username}.'
        )
        db.session.add(notification)
        
        db.session.commit()
        
        flash(f'Zamówienie #{order.id} zostało zatwierdzone. Części oznaczono jako zamówione.', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Błąd podczas zatwierdzania zamówienia: {str(e)}', 'danger')
    
    return redirect(url_for('admin.pending_parts_orders'))



@admin_bp.route('/reject-parts-order/<int:order_id>', methods=['POST'])
@login_required
def reject_parts_order(order_id):
    """Odrzuć zamówienie części"""
    if not current_user.is_administrator():
        flash('Brak dostępu.', 'danger')
        return redirect(url_for('main.index'))
    
    order = PartsOrder.query.get_or_404(order_id)
    rejection_reason = request.form.get('rejection_reason', '')
    
    if not rejection_reason:
        flash('Musisz podać powód odrzucenia.', 'warning')
        return redirect(url_for('admin.pending_parts_orders'))
    
    try:
        # Aktualizuj status zamówienia
        order.status = 'rejected'
        order.approved_by = current_user.id
        order.approved_at = datetime.utcnow()
        
        # Dodaj powód odrzucenia do notatek
        if order.notes:
            order.notes += f"\n\n[ODRZUCONE przez {current_user.username}]: {rejection_reason}"
        else:
            order.notes = f"[ODRZUCONE przez {current_user.username}]: {rejection_reason}"
        
        # Powiadom osobę zamawiającą
        notification = Notification(
            user_id=order.created_by,
            message=f'Twoje zamówienie części dla projektu "{order.project.name}" zostało odrzucone. Powód: {rejection_reason}'
        )
        db.session.add(notification)
        
        db.session.commit()
        
        flash(f'Zamówienie #{order.id} zostało odrzucone.', 'warning')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Błąd podczas odrzucania zamówienia: {str(e)}', 'danger')
    
    return redirect(url_for('admin.pending_parts_orders'))