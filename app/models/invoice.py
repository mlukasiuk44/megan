# app/models/invoice.py
from datetime import datetime
from decimal import Decimal
from app import db

class Invoice(db.Model):
    """Model faktury"""
    __tablename__ = 'invoices'
    
    id = db.Column(db.Integer, primary_key=True)
    invoice_number = db.Column(db.String(100), unique=True, nullable=False)
    supplier_id = db.Column(db.Integer, db.ForeignKey('suppliers.id'))
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    
    # Daty
    invoice_date = db.Column(db.Date, nullable=False)
    due_date = db.Column(db.Date)
    payment_date = db.Column(db.Date)
    
    # Kwoty
    net_amount = db.Column(db.Numeric(10, 2), default=0)
    vat_amount = db.Column(db.Numeric(10, 2), default=0)
    total_amount = db.Column(db.Numeric(10, 2), default=0)
    
    # Status
    status = db.Column(db.String(50), default='draft')  # draft, verified, approved, paid
    
    # Pliki
    scan_path = db.Column(db.String(200))
    ocr_text = db.Column(db.Text)  # Przechowuje rozpoznany tekst
    
    # Metadane
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    verified_at = db.Column(db.DateTime)
    verified_by_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    # Uwagi
    notes = db.Column(db.Text)
    verification_errors = db.Column(db.Text)  # JSON z błędami weryfikacji
    
    # Relacje
    supplier = db.relationship('Supplier', backref='invoices')
    project = db.relationship('Project', backref='invoices')
    items = db.relationship('InvoiceItem', backref='invoice', lazy='dynamic', cascade='all, delete-orphan')
    created_by = db.relationship('User', foreign_keys=[created_by_id])
    verified_by = db.relationship('User', foreign_keys=[verified_by_id])
    
    def calculate_totals(self):
        """Przelicz sumy faktury"""
        self.net_amount = sum(Decimal(str(item.total_price)) for item in self.items)
        self.vat_amount = self.net_amount * Decimal('0.23')  # 23% VAT
        self.total_amount = self.net_amount + self.vat_amount
        
    def get_status_display(self):
        """Zwróć czytelny status"""
        statuses = {
            'draft': 'Szkic',
            'verified': 'Zweryfikowana',
            'approved': 'Zatwierdzona',
            'paid': 'Zapłacona'
        }
        return statuses.get(self.status, self.status)
    
    def get_status_color(self):
        """Zwróć kolor dla statusu"""
        colors = {
            'draft': 'secondary',
            'verified': 'info',
            'approved': 'success',
            'paid': 'primary'
        }
        return colors.get(self.status, 'secondary')


class InvoiceItem(db.Model):
    """Pozycje na fakturze"""
    __tablename__ = 'invoice_items'
    
    id = db.Column(db.Integer, primary_key=True)
    invoice_id = db.Column(db.Integer, db.ForeignKey('invoices.id'), nullable=False)
    
    # Powiązanie z częścią (opcjonalne)
    part_id = db.Column(db.Integer, db.ForeignKey('parts.id'))
    manual_part_id = db.Column(db.Integer, db.ForeignKey('project_manual_parts.id'))
    
    # Dane pozycji
    description = db.Column(db.String(500), nullable=False)
    quantity = db.Column(db.Integer, default=1)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)
    total_price = db.Column(db.Numeric(10, 2), nullable=False)
    
    # Typ pozycji
    item_type = db.Column(db.String(50), default='part')  # part, service, other
    
    # Relacje z explicite primaryjoin
    part = db.relationship('Part', 
                          primaryjoin='InvoiceItem.part_id == Part.id',
                          backref='invoice_items')
    manual_part = db.relationship('ProjectManualPart', 
                                 primaryjoin='InvoiceItem.manual_part_id == ProjectManualPart.id',
                                 backref='invoice_items')
    
    def calculate_total(self):
        """Przelicz wartość pozycji"""
        self.total_price = self.quantity * self.unit_price


class ProjectFinancials(db.Model):
    """Podsumowanie finansowe projektu"""
    __tablename__ = 'project_financials'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), unique=True)
    
    # Koszty
    material_costs = db.Column(db.Numeric(12, 2), default=0)
    service_costs = db.Column(db.Numeric(12, 2), default=0)
    other_costs = db.Column(db.Numeric(12, 2), default=0)
    total_costs = db.Column(db.Numeric(12, 2), default=0)
    
    # Przychody
    unit_price = db.Column(db.Numeric(10, 2), default=0)
    total_revenue = db.Column(db.Numeric(12, 2), default=0)
    
    # Wynik
    profit = db.Column(db.Numeric(12, 2), default=0)
    profit_margin = db.Column(db.Numeric(5, 2), default=0)  # Procent
    
    # Statystyki
    invoice_count = db.Column(db.Integer, default=0)
    paid_amount = db.Column(db.Numeric(12, 2), default=0)
    pending_amount = db.Column(db.Numeric(12, 2), default=0)
    
    last_updated = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relacja
    project = db.relationship('Project', backref=db.backref('financials', uselist=False))
    
    def update_calculations(self):
        """Przelicz wszystkie wartości finansowe"""
        project = self.project
        
        # Sumuj koszty z faktur
        self.material_costs = 0
        self.service_costs = 0
        self.other_costs = 0
        
        for invoice in project.invoices:
            if invoice.status in ['verified', 'approved', 'paid']:
                for item in invoice.items:
                    if item.item_type == 'part':
                        self.material_costs += Decimal(str(item.total_price))
                    elif item.item_type == 'service':
                        self.service_costs += Decimal(str(item.total_price))
                    else:
                        self.other_costs += Decimal(str(item.total_price))
        
        self.total_costs = self.material_costs + self.service_costs + self.other_costs
        
        # Oblicz przychód
        self.total_revenue = self.unit_price * project.quantity
        
        # Oblicz zysk
        self.profit = self.total_revenue - self.total_costs
        
        # Oblicz marżę
        if self.total_revenue > 0:
            self.profit_margin = (self.profit / self.total_revenue) * 100
        else:
            self.profit_margin = 0
            
        # Statystyki faktur
        self.invoice_count = project.invoices.count()
        self.paid_amount = sum(Decimal(str(inv.total_amount)) for inv in project.invoices if inv.status == 'paid')
        self.pending_amount = sum(Decimal(str(inv.total_amount)) for inv in project.invoices if inv.status != 'paid')
        
        self.last_updated = datetime.utcnow()