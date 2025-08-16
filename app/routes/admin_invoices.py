# routes/admin_invoices.py
from flask import Blueprint, render_template, request, jsonify, flash, redirect, url_for, send_file
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from datetime import datetime
import os
import json
from decimal import Decimal

from app import db
from models import Invoice, InvoiceItem, Project, ProjectFinancials, Supplier
from decorators import admin_required
from utils.ocr import process_invoice_ocr  # Do implementacji
from utils.invoice_verification import verify_invoice_items  # Do implementacji

admin_invoices_bp = Blueprint('admin_invoices', __name__, url_prefix='/admin/invoices')

@admin_invoices_bp.route('/')
@login_required
@admin_required
def index():
    """Lista faktur z filtrowaniem"""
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

@admin_invoices_bp.route('/<int:id>')
@login_required
@admin_required
def details(id):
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
    available_parts = project_parts  # Można filtrować te już dodane
    
    return render_template('admin/invoices/details.html',
                         invoice=invoice,
                         project_parts=project_parts,
                         available_parts=available_parts)

@admin_invoices_bp.route('/upload', methods=['POST'])
@login_required
@admin_required
def upload():
    """Upload nowej faktury"""
    project_id = request.form.get('project_id', type=int)
    invoice_number = request.form.get('invoice_number')
    invoice_date = request.form.get('invoice_date')
    supplier_id = request.form.get('supplier_id', type=int)
    
    if not all([project_id, invoice_number, invoice_date]):
        flash('Wypełnij wszystkie wymagane pola', 'error')
        return redirect(url_for('admin_invoices.index'))
    
    # Sprawdź czy numer faktury jest unikalny
    if Invoice.query.filter_by(invoice_number=invoice_number).first():
        flash('Faktura o tym numerze już istnieje', 'error')
        return redirect(url_for('admin_invoices.index'))
    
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
            filename = f"{timestamp}_{invoice.project.project_code}_{filename}"
            
            upload_dir = os.path.join('static', 'uploads', 'invoices')
            os.makedirs(upload_dir, exist_ok=True)
            
            filepath = os.path.join(upload_dir, filename)
            file.save(filepath)
            
            invoice.scan_path = f"uploads/invoices/{filename}"
            
            # OCR jeśli zaznaczono
            if request.form.get('auto_ocr') == 'on':
                try:
                    ocr_result = process_invoice_ocr(filepath)
                    invoice.ocr_text = json.dumps(ocr_result)
                    
                    # Automatyczne wypełnienie jeśli rozpoznano
                    if 'items' in ocr_result:
                        for item_data in ocr_result['items']:
                            item = InvoiceItem(
                                description=item_data.get('description', ''),
                                quantity=item_data.get('quantity', 1),
                                unit_price=Decimal(str(item_data.get('unit_price', 0))),
                                item_type='part'
                            )
                            item.calculate_total()
                            invoice.items.append(item)
                except Exception as e:
                    flash(f'Błąd OCR: {str(e)}', 'warning')
    
    db.session.add(invoice)
    db.session.commit()
    
    # Przelicz sumy
    invoice.calculate_totals()
    db.session.commit()
    
    flash('Faktura została dodana', 'success')
    return redirect(url_for('admin_invoices.details', id=invoice.id))

@admin_invoices_bp.route('/<int:id>/status', methods=['POST'])
@login_required
@admin_required
def update_status(id):
    """Aktualizacja statusu faktury"""
    invoice = Invoice.query.get_or_404(id)
    data = request.get_json()
    
    new_status = data.get('status')
    if new_status not in ['draft', 'verified', 'approved', 'paid']:
        return jsonify({'success': False, 'message': 'Nieprawidłowy status'}), 400
    
    # Weryfikacja przy zmianie na 'verified'
    if new_status == 'verified' and invoice.status == 'draft':
        errors = verify_invoice_items(invoice)
        if errors:
            invoice.verification_errors = json.dumps(errors)
            db.session.commit()
            return jsonify({
                'success': False, 
                'message': 'Znaleziono błędy weryfikacji',
                'errors': errors
            }), 400
        
        invoice.verified_at = datetime.utcnow()
        invoice.verified_by_id = current_user.id
        invoice.verification_errors = None
    
    # Zapisz datę zapłaty
    if new_status == 'paid':
        payment_date = data.get('payment_date')
        if payment_date:
            invoice.payment_date = datetime.strptime(payment_date, '%Y-%m-%d').date()
        else:
            invoice.payment_date = datetime.utcnow().date()
    
    invoice.status = new_status
    db.session.commit()
    
    # Aktualizuj finansę projektu
    update_project_financials(invoice.project_id)
    
    return jsonify({'success': True, 'message': 'Status zaktualizowany'})

@admin_invoices_bp.route('/<int:id>/items', methods=['POST'])
@login_required
@admin_required
def add_item(id):
    """Dodaj pozycję do faktury"""
    invoice = Invoice.query.get_or_404(id)
    data = request.get_json()
    
    item = InvoiceItem(
        invoice_id=invoice.id,
        description=data.get('description'),
        quantity=int(data.get('quantity', 1)),
        unit_price=Decimal(str(data.get('unit_price', 0))),
        item_type=data.get('item_type', 'part')
    )
    
    # Powiąż z częścią jeśli wybrano
    if data.get('part_id') and data.get('item_type') == 'part':
        part_type = data.get('part_type', 'standard')
        if part_type == 'standard':
            item.part_id = data.get('part_id')
        else:
            item.manual_part_id = data.get('part_id')
    
    item.calculate_total()
    db.session.add(item)
    
    # Przelicz fakturę
    invoice.calculate_totals()
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Pozycja dodana'})

@admin_invoices_bp.route('/items/<int:id>', methods=['DELETE'])
@login_required
@admin_required
def delete_item(id):
    """Usuń pozycję z faktury"""
    item = InvoiceItem.query.get_or_404(id)
    invoice = item.invoice
    
    db.session.delete(item)
    invoice.calculate_totals()
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Pozycja usunięta'})

@admin_invoices_bp.route('/<int:id>/recalculate', methods=['POST'])
@login_required
@admin_required
def recalculate(id):
    """Przelicz sumy faktury"""
    invoice = Invoice.query.get_or_404(id)
    invoice.calculate_totals()
    db.session.commit()
    
    # Aktualizuj finansę projektu
    update_project_financials(invoice.project_id)
    
    return jsonify({'success': True, 'message': 'Sumy przeliczone'})

@admin_invoices_bp.route('/<int:id>/scan')
@login_required
@admin_required
def scan(id):
    """Wyświetl skan faktury"""
    invoice = Invoice.query.get_or_404(id)
    if not invoice.scan_path:
        abort(404)
    
    filepath = os.path.join('static', invoice.scan_path)
    return send_file(filepath)

@admin_invoices_bp.route('/<int:id>/download')
@login_required
@admin_required
def download(id):
    """Pobierz skan faktury"""
    invoice = Invoice.query.get_or_404(id)
    if not invoice.scan_path:
        abort(404)
    
    filepath = os.path.join('static', invoice.scan_path)
    return send_file(filepath, as_attachment=True, 
                    download_name=f"faktura_{invoice.invoice_number}.pdf")

@admin_invoices_bp.route('/<int:id>', methods=['DELETE'])
@login_required
@admin_required
def delete_invoice(id):
    """Usuń fakturę"""
    invoice = Invoice.query.get_or_404(id)
    project_id = invoice.project_id
    
    # Usuń plik skanu jeśli istnieje
    if invoice.scan_path:
        try:
            os.remove(os.path.join('static', invoice.scan_path))
        except:
            pass
    
    db.session.delete(invoice)
    db.session.commit()
    
    # Aktualizuj finansę projektu
    update_project_financials(project_id)
    
    return jsonify({'success': True, 'message': 'Faktura usunięta'})


def update_project_financials(project_id):
    """Aktualizuj podsumowanie finansowe projektu"""
    project = Project.query.get(project_id)
    if not project:
        return
    
    # Znajdź lub utwórz rekord finansów
    financials = ProjectFinancials.query.filter_by(project_id=project_id).first()
    if not financials:
        financials = ProjectFinancials(project_id=project_id)
        db.session.add(financials)
    
    # Ustaw cenę sprzedaży jeśli jest
    if hasattr(project, 'sell_price') and project.sell_price:
        financials.unit_price = project.sell_price
    
    # Przelicz
    financials.update_calculations()
    db.session.commit()


# Dodaj route dla skanera mobilnego
@admin_invoices_bp.route('/scanner')
@login_required
@admin_required
def scanner():
    """Strona skanera mobilnego"""
    projects = Project.query.filter(
        Project.status.in_(['approved', 'in_progress'])
    ).order_by(Project.name).all()
    
    return render_template('admin/invoices/scanner.html', projects=projects)


@admin_invoices_bp.route('/scan', methods=['POST'])
@login_required
@admin_required
def scan_invoice():
    """Endpoint dla skanowania mobilnego"""
    if 'image' not in request.files:
        return jsonify({'error': 'Brak obrazu'}), 400
    
    file = request.files['image']
    project_code = request.form.get('project_code')
    
    # Znajdź projekt po kodzie
    project = Project.query.filter_by(project_code=project_code).first()
    if not project:
        return jsonify({'error': 'Nie znaleziono projektu o podanym kodzie'}), 404
    
    # Zapisz plik
    filename = secure_filename(file.filename)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f"scan_{timestamp}_{project_code}_{filename}"
    
    upload_dir = os.path.join('static', 'uploads', 'invoices', 'temp')
    os.makedirs(upload_dir, exist_ok=True)
    
    filepath = os.path.join(upload_dir, filename)
    file.save(filepath)
    
    # Przetwórz OCR
    try:
        ocr_result = process_invoice_ocr(filepath)
        
        # Utwórz fakturę na podstawie OCR
        invoice = Invoice(
            project_id=project.id,
            invoice_number=ocr_result.get('invoice_number', f'SCAN_{timestamp}'),
            supplier_id=find_supplier_by_name(ocr_result.get('supplier_name')),
            invoice_date=parse_date(ocr_result.get('date')) or datetime.utcnow().date(),
            scan_path=f"uploads/invoices/{filename}",
            ocr_text=json.dumps(ocr_result),
            status='draft',
            created_by_id=current_user.id,
            notes=f"Zeskanowane mobilnie: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        )
        
        # Przenieś plik do właściwego katalogu
        new_path = os.path.join('static', 'uploads', 'invoices', filename)
        os.rename(filepath, new_path)
        
        # Dodaj pozycje jeśli rozpoznano
        if 'items' in ocr_result:
            for item_data in ocr_result['items']:
                item = InvoiceItem(
                    description=item_data.get('description', 'Pozycja z OCR'),
                    quantity=int(item_data.get('quantity', 1)),
                    unit_price=Decimal(str(item_data.get('unit_price', 0))),
                    item_type='part'
                )
                item.calculate_total()
                invoice.items.append(item)
        
        # Jeśli rozpoznano sumę, ale nie pozycje
        elif 'total_amount' in ocr_result:
            item = InvoiceItem(
                description='Suma z faktury (do weryfikacji)',
                quantity=1,
                unit_price=Decimal(str(ocr_result.get('net_amount', ocr_result.get('total_amount')))),
                item_type='other'
            )
            item.calculate_total()
            invoice.items.append(item)
        
        db.session.add(invoice)
        invoice.calculate_totals()
        db.session.commit()
        
        return jsonify({
            'success': True,
            'invoice_id': invoice.id,
            'redirect_url': url_for('admin_invoices.details', id=invoice.id)
        })
        
    except Exception as e:
        # W razie błędu OCR, utwórz fakturę bez danych
        invoice = Invoice(
            project_id=project.id,
            invoice_number=f'SCAN_{timestamp}',
            invoice_date=datetime.utcnow().date(),
            scan_path=f"uploads/invoices/{filename}",
            status='draft',
            created_by_id=current_user.id,
            notes=f"Błąd OCR: {str(e)}",
            verification_errors=json.dumps(['Nie udało się automatycznie rozpoznać danych'])
        )
        
        # Przenieś plik
        new_path = os.path.join('static', 'uploads', 'invoices', filename)
        os.rename(filepath, new_path)
        
        db.session.add(invoice)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'invoice_id': invoice.id,
            'ocr_error': str(e),
            'redirect_url': url_for('admin_invoices.details', id=invoice.id)
        })


def find_supplier_by_name(name):
    """Znajdź dostawcę po nazwie (przybliżone dopasowanie)"""
    if not name:
        return None
    
    # Dokładne dopasowanie
    supplier = Supplier.query.filter(
        db.func.lower(Supplier.name) == name.lower()
    ).first()
    
    if supplier:
        return supplier.id
    
    # Przybliżone dopasowanie
    supplier = Supplier.query.filter(
        Supplier.name.ilike(f'%{name}%')
    ).first()
    
    return supplier.id if supplier else None


def parse_date(date_str):
    """Parsuj datę z różnych formatów"""
    if not date_str:
        return None
    
    formats = [
        '%Y-%m-%d',
        '%d-%m-%Y',
        '%d.%m.%Y',
        '%d/%m/%Y',
        '%Y.%m.%d',
        '%Y/%m/%d'
    ]
    
    for fmt in formats:
        try:
            return datetime.strptime(date_str, fmt).date()
        except:
            continue
    
    return None