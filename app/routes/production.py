#production.py
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, make_response, current_app
from flask_login import login_required, current_user
from datetime import datetime
# Dodaj te importy na początku pliku production.py
from flask import make_response
from io import BytesIO
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import PageBreak, KeepTogether
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm, mm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
import urllib.parse
import os
import tempfile
import urllib.request
from reportlab.pdfbase.pdfmetrics import registerFontFamily

from .. import db
from ..models import Project, ChairModel, ProjectPart, Part, Supplier, EmailTemplate, EmailLog, Notification, User, Role, PartCategory,PartsOrder, PartsOrderItem
from ..forms.production import UpdatePartsForm, OrderPartsForm, create_part_update_form, AddPartForm, EditPartForm
from ..services.email_service import send_parts_order_email
from ..services.notification_service import notify_about_part_order, notify_about_project_completion
# Na początku pliku dodaj import
from ..models import ProjectManualPart
from ..forms.production import (
    ManualPartForm, EditManualPartForm, UpdateManualPartsForm, 
    OrderManualPartsForm, ImportPartsFromSpecificationForm,
    create_manual_part_update_form
)

from flask import send_file
import csv
import io
try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, PatternFill
    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False
    

# Create the blueprint
production_bp = Blueprint('production', __name__, url_prefix='/production')

# Fragment do zastąpienia w production.py - funkcja print_card

# Fragment do zastąpienia w production.py - funkcja print_card

@production_bp.route('/card/<int:project_id>/print')
@login_required
def print_card(project_id):
    """Generate PDF version of production card with ALL information from card.html"""
    project = Project.query.get_or_404(project_id)
    
    # Manager nie ma dostępu do drukowania karty produkcyjnej
    if current_user.role.name == 'Manager':
        flash('Nie masz dostępu do drukowania karty produkcyjnej.', 'danger')
        return redirect(url_for('project.list'))
    
    # Check if project is approved
    if project.status not in ['approved', 'in_progress', 'completed']:
        flash('Ten projekt nie jest jeszcze zatwierdzony do produkcji.', 'warning')
        return redirect(url_for('project.details', id=project.id))
    
    # Get all project parts (standard)
    project_parts = ProjectPart.query.filter_by(project_id=project.id).all()
    
    # Get manual parts
    manual_parts = ProjectManualPart.query.filter_by(project_id=project.id).all()
    
    # Group standard parts by category
    parts_grouped_by_category = {}
    for project_part in project_parts:
        if project_part.part and project_part.part.category:
            category_name = project_part.part.category.name
            if category_name not in parts_grouped_by_category:
                parts_grouped_by_category[category_name] = []
            parts_grouped_by_category[category_name].append(project_part)
    
    # Group manual parts by category
    manual_parts_by_category = {}
    for part in manual_parts:
        category = part.category or 'Inne'
        if category not in manual_parts_by_category:
            manual_parts_by_category[category] = []
        manual_parts_by_category[category].append(part)
    
    # Create PDF
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, 
        pagesize=A4,
        rightMargin=1.5*cm,
        leftMargin=1.5*cm,
        topMargin=1.5*cm,
        bottomMargin=1.5*cm
    )
    
    # Helper function to handle Polish characters
    def safe_polish_text(text):
        """Replace Polish characters with ASCII equivalents"""
        if text is None:
            return ''
        text = str(text)
        replacements = {
            'ą': 'a', 'ć': 'c', 'ę': 'e', 'ł': 'l', 'ń': 'n', 
            'ó': 'o', 'ś': 's', 'ź': 'z', 'ż': 'z',
            'Ą': 'A', 'Ć': 'C', 'Ę': 'E', 'Ł': 'L', 'Ń': 'N',
            'Ó': 'O', 'Ś': 'S', 'Ź': 'Z', 'Ż': 'Z'
        }
        for pl_char, ascii_char in replacements.items():
            text = text.replace(pl_char, ascii_char)
        return text
    
    # Container for the 'Flowable' objects
    elements = []
    
    # Define styles
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Title'],
        fontName='Helvetica-Bold',
        fontSize=20,
        textColor=colors.HexColor('#1a237e'),
        spaceAfter=15,
        alignment=TA_CENTER,
        leading=24
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=14,
        textColor=colors.HexColor('#1a237e'),
        spaceAfter=10,
        spaceBefore=15,
        leading=18
    )
    
    subheading_style = ParagraphStyle(
        'CustomSubheading',
        parent=styles['Heading3'],
        fontName='Helvetica-Bold',
        fontSize=11,
        textColor=colors.HexColor('#2c3e50'),
        spaceAfter=6,
        spaceBefore=8,
        leading=14
    )
    
    normal_style = ParagraphStyle(
        'CustomNormal',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        textColor=colors.black,
        leading=11,
        alignment=TA_LEFT
    )
    
    small_style = ParagraphStyle(
        'SmallStyle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8,
        textColor=colors.black,
        leading=10,
        alignment=TA_LEFT
    )
    
    # === HEADER ===
    company_title = Paragraph(
        safe_polish_text("<b>MEGAN SEATING</b><br/><font size='10'>System Zarzadzania Produkcja</font>"), 
        title_style
    )
    elements.append(company_title)
    elements.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#1a237e')))
    elements.append(Spacer(1, 10))
    
    # Project title
    project_title = Paragraph(
        safe_polish_text(f"<b>Karta Produkcyjna: {project.name}</b>"), 
        title_style
    )
    elements.append(project_title)
    elements.append(Spacer(1, 15))
    
    # === INFORMACJE PODSTAWOWE ===
    elements.append(Paragraph(safe_polish_text("Informacje podstawowe"), heading_style))
    
    basic_info_data = []
    basic_info_data.append([
        Paragraph(f'<b>{safe_polish_text("Klient:")}</b>', normal_style),
        Paragraph(safe_polish_text(project.client_name or 'N/A'), normal_style),
        Paragraph(f'<b>{safe_polish_text("Status:")}</b>', normal_style),
        Paragraph(safe_polish_text(project.get_status_display()), normal_style)
    ])
    basic_info_data.append([
        Paragraph(f'<b>{safe_polish_text("Ilosc miejsc:")}</b>', normal_style),
        Paragraph(str(project.quantity), normal_style),
        Paragraph(f'<b>{safe_polish_text("Priorytet:")}</b>', normal_style),
        Paragraph(safe_polish_text(project.get_priority_display()), normal_style)
    ])
    basic_info_data.append([
        Paragraph(f'<b>{safe_polish_text("Termin realizacji:")}</b>', normal_style),
        Paragraph(project.deadline.strftime('%d.%m.%Y'), normal_style),
        Paragraph(f'<b>{safe_polish_text("Postep ogolny:")}</b>', normal_style),
        Paragraph(f'{project.completion_percentage()}%', normal_style)
    ])
    
    # Dodaj informacje o modelu jeśli istnieje
    if project.model:
        basic_info_data.append([
            Paragraph(f'<b>{safe_polish_text("Model krzesla:")}</b>', normal_style),
            Paragraph(safe_polish_text(project.model.name), normal_style),
            Paragraph(f'<b>{safe_polish_text("Wymaga montazu:")}</b>', normal_style),
            Paragraph(safe_polish_text('TAK' if project.assembly_required else 'NIE'), normal_style)
        ])
    
    basic_info_table = Table(basic_info_data, colWidths=[4*cm, 4*cm, 4*cm, 4*cm])
    basic_info_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e0e0e0')),
    ]))
    elements.append(basic_info_table)
    elements.append(Spacer(1, 15))
    
    # === WYMIARY I ILOŚCI ===
    if project.configuration:
        elements.append(Paragraph(safe_polish_text("Wymiary i ilosci"), heading_style))
        
        dimensions_data = []
        dimensions_data.append([
            Paragraph(f'<b>{safe_polish_text("Szerokosc siedziska:")}</b>', normal_style),
            Paragraph(f'{project.configuration.seat_width or "-"} cm', normal_style),
            Paragraph(f'<b>{safe_polish_text("Glebokosc siedziska:")}</b>', normal_style),
            Paragraph(f'{project.configuration.seat_depth or "-"} cm', normal_style)
        ])
        dimensions_data.append([
            Paragraph(f'<b>{safe_polish_text("Wysokosc calkowita:")}</b>', normal_style),
            Paragraph(f'{project.configuration.total_height or "-"} cm', normal_style),
            Paragraph(f'<b>{safe_polish_text("Wysokosc oparcia:")}</b>', normal_style),
            Paragraph(f'{project.configuration.backrest_height or "-"} cm', normal_style)
        ])
        dimensions_data.append([
            Paragraph(f'<b>{safe_polish_text("1-osobowe:")}</b>', normal_style),
            Paragraph(f'{project.quantity_1person or 0} szt.', normal_style),
            Paragraph(f'<b>{safe_polish_text("2-osobowe:")}</b>', normal_style),
            Paragraph(f'{project.quantity_2person or 0} szt.', normal_style)
        ])
        dimensions_data.append([
            Paragraph(f'<b>{safe_polish_text("Straponteny:")}</b>', normal_style),
            Paragraph(f'{project.quantity_straponteny or 0} szt.', normal_style),
            '', ''
        ])
        
        dimensions_table = Table(dimensions_data, colWidths=[4*cm, 4*cm, 4*cm, 4*cm])
        dimensions_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e0e0e0')),
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f0f7ff')),
        ]))
        elements.append(dimensions_table)
        elements.append(Spacer(1, 15))
    
    # === INFORMACJE O HALI ===
    elements.append(Paragraph(safe_polish_text("Informacje o hali"), heading_style))
    
    hall_data = []
    hall_data.append([
        Paragraph(f'<b>{safe_polish_text("Pochyl widowni:")}</b>', normal_style),
        Paragraph(f'{project.hall_slope_percentage or 0}%', normal_style),
        Paragraph(f'<b>{safe_polish_text("Montaz do podlogi:")}</b>', normal_style),
        Paragraph(safe_polish_text('TAK' if project.mounting_to_floor else 'NIE'), normal_style)
    ])
    
    hall_table = Table(hall_data, colWidths=[4*cm, 4*cm, 4*cm, 4*cm])
    hall_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e0e0e0')),
    ]))
    elements.append(hall_table)
    elements.append(Spacer(1, 20))
    
    # === KONFIGURACJA KRZESŁA - SZCZEGÓŁY ===
    if project.configuration:
        elements.append(Paragraph(safe_polish_text("Konfiguracja krzesla - szczegoly"), heading_style))
        
        config_data = []
        
        # 6. SIEDZISKO
        config_data.append([
            Paragraph(f'<b>{safe_polish_text("SIEDZISKO")}</b>', subheading_style),
            '', '', ''
        ])
        config_data.append([
            Paragraph(safe_polish_text('Typ:'), small_style),
            Paragraph(safe_polish_text(project.configuration.seat_type or 'nie okreslono'), small_style),
            Paragraph(safe_polish_text('Pianka:'), small_style),
            Paragraph(safe_polish_text(project.configuration.seat_foam_type or 'nie okreslono'), small_style)
        ])
        config_data.append([
            Paragraph(safe_polish_text('Szerokosc:'), small_style),
            Paragraph(f'{project.configuration.seat_width or "-"} cm', small_style),
            Paragraph(safe_polish_text('Glebokosc:'), small_style),
            Paragraph(f'{project.configuration.seat_depth or "-"} cm', small_style)
        ])
        config_data.append([
            Paragraph(safe_polish_text('Rama/wklad:'), small_style),
            Paragraph(safe_polish_text('TAK' if project.configuration.seat_frame else 'NIE'), small_style),
            Paragraph(safe_polish_text('Spowalniacz:'), small_style),
            Paragraph(safe_polish_text('TAK' if project.configuration.has_retarder else 'NIE'), small_style)
        ])
        if project.configuration.retarder_type:
            config_data.append([
                Paragraph(safe_polish_text('Typ spowalniacza:'), small_style),
                Paragraph(safe_polish_text(project.configuration.retarder_type), small_style),
                '', ''
            ])
        
        # 7. OPARCIE
        config_data.append([
            Paragraph(f'<b>{safe_polish_text("OPARCIE")}</b>', subheading_style),
            '', '', ''
        ])
        config_data.append([
            Paragraph(safe_polish_text('Typ:'), small_style),
            Paragraph(safe_polish_text(project.configuration.backrest_type or 'nie okreslono'), small_style),
            Paragraph(safe_polish_text('Wysokosc:'), small_style),
            Paragraph(f'{project.configuration.backrest_height or "-"} cm', small_style)
        ])
        config_data.append([
            Paragraph(safe_polish_text('Pianka:'), small_style),
            Paragraph(safe_polish_text(project.configuration.backrest_foam_type or 'nie okreslono'), small_style),
            Paragraph(safe_polish_text('Rama/wklad:'), small_style),
            Paragraph(safe_polish_text('TAK' if project.configuration.backrest_frame else 'NIE'), small_style)
        ])
        config_data.append([
            Paragraph(safe_polish_text('Zaglowek:'), small_style),
            Paragraph(safe_polish_text('TAK' if project.configuration.has_headrest else 'NIE'), small_style),
            '', ''
        ])
        
        # 5. PODŁOKIETNIK
        if project.configuration.armrest_type:
            config_data.append([
                Paragraph(f'<b>{safe_polish_text("PODLOKIETNIK")}</b>', subheading_style),
                '', '', ''
            ])
            config_data.append([
                Paragraph(safe_polish_text('Typ:'), small_style),
                Paragraph(safe_polish_text(project.configuration.armrest_type or 'brak'), small_style),
                Paragraph(safe_polish_text('Wkladka:'), small_style),
                Paragraph(safe_polish_text('TAK' if project.configuration.armrest_insert else 'NIE'), small_style)
            ])
        
        # 4. BOCZEK
        if project.configuration.side_panels:
            config_data.append([
                Paragraph(f'<b>{safe_polish_text("BOCZKI")}</b>', subheading_style),
                '', '', ''
            ])
            config_data.append([
                Paragraph(safe_polish_text('Pozycja:'), small_style),
                Paragraph(safe_polish_text(project.configuration.side_panels or 'brak'), small_style),
                '', ''
            ])
        
        # 8. TKANINA
        if project.configuration.fabric_type:
            config_data.append([
                Paragraph(f'<b>{safe_polish_text("TKANINA I PRZESZYCIE")}</b>', subheading_style),
                '', '', ''
            ])
            config_data.append([
                Paragraph(safe_polish_text('Rodzaj tkaniny:'), small_style),
                Paragraph(safe_polish_text(project.configuration.fabric_type or 'nie okreslono'), small_style),
                '', ''
            ])
            if project.configuration.stitching_pattern:
                config_data.append([
                    Paragraph(safe_polish_text('Wzor przeszycia:'), small_style),
                    Paragraph(safe_polish_text(project.configuration.stitching_pattern), small_style),
                    '', ''
                ])
        
        # 10. AKCESORIA
        if any([project.configuration.cup_holders, project.configuration.has_table, project.configuration.has_writing_pad]):
            config_data.append([
                Paragraph(f'<b>{safe_polish_text("AKCESORIA")}</b>', subheading_style),
                '', '', ''
            ])
            if project.configuration.cup_holders:
                config_data.append([
                    Paragraph(safe_polish_text('Uchwyty na kubki:'), small_style),
                    Paragraph(safe_polish_text(project.configuration.cup_holders), small_style),
                    '', ''
                ])
            config_data.append([
                Paragraph(safe_polish_text('Stoliki:'), small_style),
                Paragraph(safe_polish_text('TAK' if project.configuration.has_table else 'NIE'), small_style),
                Paragraph(safe_polish_text('Pulpity:'), small_style),
                Paragraph(safe_polish_text('TAK' if project.configuration.has_writing_pad else 'NIE'), small_style)
            ])
        
        # 11. NUMERACJA
        if project.configuration.has_seat_numbers or project.configuration.has_row_numbers:
            config_data.append([
                Paragraph(f'<b>{safe_polish_text("NUMERACJA")}</b>', subheading_style),
                '', '', ''
            ])
            config_data.append([
                Paragraph(safe_polish_text('Numeracja miejsc:'), small_style),
                Paragraph(safe_polish_text('TAK' if project.configuration.has_seat_numbers else 'NIE'), small_style),
                Paragraph(safe_polish_text('Typ:'), small_style),
                Paragraph(safe_polish_text(project.configuration.seat_number_type or '-'), small_style)
            ])
            config_data.append([
                Paragraph(safe_polish_text('Numeracja rzedow:'), small_style),
                Paragraph(safe_polish_text('TAK' if project.configuration.has_row_numbers else 'NIE'), small_style),
                Paragraph(safe_polish_text('Typ:'), small_style),
                Paragraph(safe_polish_text(project.configuration.row_number_type or '-'), small_style)
            ])
        
        # 12. KOLORY
        if project.configuration.metal_color or project.configuration.wood_color:
            config_data.append([
                Paragraph(f'<b>{safe_polish_text("KOLORY")}</b>', subheading_style),
                '', '', ''
            ])
            if project.configuration.metal_color:
                config_data.append([
                    Paragraph(safe_polish_text('Kolor metalu:'), small_style),
                    Paragraph(safe_polish_text(project.configuration.metal_color), small_style),
                    '', ''
                ])
            if project.configuration.wood_color:
                config_data.append([
                    Paragraph(safe_polish_text('Kolor drewna:'), small_style),
                    Paragraph(safe_polish_text(project.configuration.wood_color), small_style),
                    '', ''
                ])
        
        # Create configuration table
        if config_data:
            config_table = Table(config_data, colWidths=[3.5*cm, 4.5*cm, 3.5*cm, 4.5*cm])
            config_table.setStyle(TableStyle([
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 0), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
                ('TOPPADDING', (0, 0), (-1, -1), 3),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e0e0e0')),
            ]))
            elements.append(config_table)
            elements.append(Spacer(1, 20))
    
    # === SPECYFIKACJA CZĘŚCI (jeśli istnieje) ===
    if project.configuration and project.configuration.manual_parts_specification:
        elements.append(Paragraph(safe_polish_text("Specyfikacja czesci"), heading_style))
        
        spec_lines = project.configuration.manual_parts_specification.split('\n')
        spec_text = ''
        for line in spec_lines:
            if line.strip():
                spec_text += safe_polish_text(line.strip()) + '<br/>'
        
        spec_para = Paragraph(spec_text, small_style)
        spec_table = Table([[spec_para]], colWidths=[16*cm])
        spec_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#fff9e6')),
            ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#ffc107')),
            ('TOPPADDING', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
            ('LEFTPADDING', (0, 0), (-1, -1), 10),
            ('RIGHTPADDING', (0, 0), (-1, -1), 10),
        ]))
        elements.append(spec_table)
        elements.append(PageBreak())
    
    # === CZĘŚCI DO PRODUKCJI ===
    elements.append(Paragraph(safe_polish_text("Czesci do produkcji"), heading_style))
    elements.append(Spacer(1, 10))
    
    # Części standardowe
    if parts_grouped_by_category:
        elements.append(Paragraph(safe_polish_text("Czesci standardowe"), subheading_style))
        for category_name, parts in parts_grouped_by_category.items():
            category_color = get_category_color(category_name)
            
            # Category header
            cat_header = Table([[
                Paragraph(f'<font color="white"><b>{safe_polish_text(category_name.upper())}</b></font>',
                         ParagraphStyle('CatHeader', fontSize=10, alignment=TA_CENTER, textColor=colors.white, fontName='Helvetica-Bold'))
            ]], colWidths=[16*cm])
            cat_header.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor(category_color)),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('TOPPADDING', (0, 0), (-1, -1), 5),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ]))
            elements.append(cat_header)
            
            # Parts table
            parts_data = [[
                Paragraph(f'<b>{safe_polish_text("Czesc")}</b>', small_style),
                Paragraph(f'<b>{safe_polish_text("Wymagane")}</b>', small_style),
                Paragraph(f'<b>{safe_polish_text("Zamowione")}</b>', small_style),
                Paragraph(f'<b>{safe_polish_text("Otrzymane")}</b>', small_style),
                Paragraph(f'<b>{safe_polish_text("Status")}</b>', small_style),
                Paragraph(f'<b>{safe_polish_text("Postep")}</b>', small_style)
            ]]
            
            for project_part in parts:
                if project_part.part:
                    # Pobierz ordered_quantity bezpiecznie
                    ordered_qty = 0
                    if hasattr(project_part, 'ordered_quantity'):
                        ordered_qty = project_part.ordered_quantity or 0
                    elif project_part.status in ['ordered', 'received']:
                        ordered_qty = project_part.required_quantity
                    
                    order_percentage = int((ordered_qty / project_part.required_quantity * 100)) if project_part.required_quantity > 0 else 0
                    receive_percentage = project_part.completion_percentage()
                    
                    parts_data.append([
                        Paragraph(safe_polish_text(project_part.part.name), small_style),
                        Paragraph(str(project_part.required_quantity), small_style),
                        Paragraph(str(ordered_qty), small_style),
                        Paragraph(str(project_part.received_quantity), small_style),
                        Paragraph(safe_polish_text(project_part.get_status_display()), small_style),
                        Paragraph(f'Z:{order_percentage}% O:{receive_percentage}%', small_style)
                    ])
            
            parts_table = Table(parts_data, colWidths=[5.5*cm, 2.5*cm, 2.5*cm, 2.5*cm, 2*cm, 2*cm])
            parts_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f8f9fa')),
                ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
                ('ALIGN', (0, 0), (0, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 0), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                ('TOPPADDING', (0, 0), (-1, -1), 4),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e0e0e0')),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#fafafa')]),
            ]))
            elements.append(parts_table)
            elements.append(Spacer(1, 10))
    
    # Części ręczne
    if manual_parts_by_category:
        elements.append(Paragraph(safe_polish_text("Czesci reczne"), subheading_style))
        for category_name, parts in manual_parts_by_category.items():
            category_color = get_category_color(category_name)
            
            # Category header
            cat_header = Table([[
                Paragraph(f'<font color="white"><b>{safe_polish_text(category_name.upper())}</b></font>',
                         ParagraphStyle('CatHeader', fontSize=10, alignment=TA_CENTER, textColor=colors.white, fontName='Helvetica-Bold'))
            ]], colWidths=[16*cm])
            cat_header.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor(category_color)),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('TOPPADDING', (0, 0), (-1, -1), 5),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ]))
            elements.append(cat_header)
            
            # Manual parts table
            parts_data = [[
                Paragraph(f'<b>{safe_polish_text("Czesc")}</b>', small_style),
                Paragraph(f'<b>{safe_polish_text("Dostawca")}</b>', small_style),
                Paragraph(f'<b>{safe_polish_text("Wymagane")}</b>', small_style),
                Paragraph(f'<b>{safe_polish_text("Zamowione")}</b>', small_style),
                Paragraph(f'<b>{safe_polish_text("Otrzymane")}</b>', small_style),
                Paragraph(f'<b>{safe_polish_text("Status")}</b>', small_style)
            ]]
            
            for part in parts:
                # Pobierz ordered_quantity bezpiecznie
                ordered_qty = 0
                if hasattr(part, 'ordered_quantity'):
                    ordered_qty = part.ordered_quantity or 0
                elif part.status in ['ordered', 'received']:
                    ordered_qty = part.required_quantity
                    
                parts_data.append([
                    Paragraph(safe_polish_text(part.part_name), small_style),
                    Paragraph(safe_polish_text(part.supplier_name or '-'), small_style),
                    Paragraph(str(part.required_quantity), small_style),
                    Paragraph(str(ordered_qty), small_style),
                    Paragraph(str(part.received_quantity or 0), small_style),
                    Paragraph(safe_polish_text(part.get_status_display()), small_style)
                ])
            
            parts_table = Table(parts_data, colWidths=[5*cm, 3.5*cm, 2*cm, 2*cm, 2*cm, 2.5*cm])
            parts_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f8f9fa')),
                ('ALIGN', (2, 0), (-1, -1), 'CENTER'),
                ('ALIGN', (0, 0), (1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 0), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                ('TOPPADDING', (0, 0), (-1, -1), 4),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e0e0e0')),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#fafafa')]),
            ]))
            elements.append(parts_table)
            elements.append(Spacer(1, 10))
    
    # === PODSUMOWANIE ===
    elements.append(Spacer(1, 20))
    elements.append(Paragraph(safe_polish_text("Podsumowanie"), heading_style))
    
    # Calculate totals
    total_parts = len(project_parts) + len(manual_parts)
    ordered_parts = sum(1 for p in project_parts if p.status == 'ordered') + sum(1 for p in manual_parts if p.status == 'ordered')
    received_parts = sum(1 for p in project_parts if p.status == 'received') + sum(1 for p in manual_parts if p.status == 'received')
    
    summary_data = [
        [Paragraph(f'<b>{safe_polish_text("Lacznie czesci:")}</b>', normal_style),
         Paragraph(str(total_parts), normal_style),
         Paragraph(f'<b>{safe_polish_text("Zamowione:")}</b>', normal_style),
         Paragraph(str(ordered_parts), normal_style)],
        [Paragraph(f'<b>{safe_polish_text("Otrzymane:")}</b>', normal_style),
         Paragraph(str(received_parts), normal_style),
         Paragraph(f'<b>{safe_polish_text("Postep:")}</b>', normal_style),
         Paragraph(f'{project.completion_percentage()}%', normal_style)]
    ]
    
    summary_table = Table(summary_data, colWidths=[4*cm, 4*cm, 4*cm, 4*cm])
    summary_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#e3f2fd')),
        ('BOX', (0, 0), (-1, -1), 1.5, colors.HexColor('#007bff')),
    ]))
    elements.append(summary_table)
    
    # Footer
    elements.append(Spacer(1, 30))
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#e0e0e0')))
    elements.append(Spacer(1, 10))
    
    footer_style = ParagraphStyle(
        'Footer',
        parent=normal_style,
        fontSize=8,
        textColor=colors.HexColor('#757575'),
        alignment=TA_CENTER
    )
    
    footer_text = safe_polish_text(f"Wygenerowano: {datetime.now().strftime('%d.%m.%Y %H:%M')} przez {current_user.username}")
    elements.append(Paragraph(footer_text, footer_style))
    elements.append(Paragraph(safe_polish_text("(c) 2025 Megan Seating - System Zarzadzania Produkcja"), footer_style))
    
    # Build PDF
    doc.build(elements)
    
    # Prepare response
    buffer.seek(0)
    response = make_response(buffer.read())
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = f'attachment; filename=karta_produkcyjna_{project.id}_{datetime.now().strftime("%Y%m%d")}.pdf'
    
    return response


# Helper functions for colors
def get_status_color(status):
    """Return color for status"""
    colors_map = {
        'submitted': '#757575',
        'approved': '#2e7d32',
        'in_progress': '#f57c00',
        'completed': '#0288d1',
        'rejected': '#c62828',
        'ordered': '#ef6c00',
        'received': '#00897b'
    }
    return colors_map.get(status, '#000000')


def get_priority_color(priority):
    """Return color for priority"""
    colors_map = {
        'normal': '#2e7d32',
        'urgent': '#ef6c00',
        'very_urgent': '#c62828'
    }
    return colors_map.get(priority, '#000000')


def get_category_color(category_name):
    """Return color for category"""
    colors_map = {
        'drewno': '#6d4c41',
        'metal': '#546e7a',
        'pianka': '#4fc3f7',
        'inne': '#757575',
        'michał': '#7b1fa2'
    }
    return colors_map.get(category_name.lower(), '#424242')



# Zaktualizuj funkcję card w production.py

@production_bp.route('/card/<int:project_id>')
@login_required
def card(project_id):
    project = Project.query.get_or_404(project_id)
    
    # Manager nie ma dostępu do karty produkcyjnej
    if current_user.role.name == 'Manager':
        flash('Nie masz dostępu do karty produkcyjnej.', 'danger')
        return redirect(url_for('project.list'))
    
    # Check if project is approved
    if project.status not in ['approved', 'in_progress', 'completed']:
        flash('This project is not yet approved for production.', 'warning')
        return redirect(url_for('project.details', id=project.id))
    
    # Get all categories for filtering and adding parts
    categories = PartCategory.query.all()
    
    # Get parts for each category
    parts_by_category = {}
    for category in categories:
        parts_by_category[category.id] = Part.query.filter_by(category_id=category.id).all()
    
    # Get all project parts
    project_parts = ProjectPart.query.filter_by(project_id=project.id).all()
    
    # Group project parts by category
    parts_grouped_by_category = {}
    for project_part in project_parts:
        category_name = project_part.part.category.name
        if category_name not in parts_grouped_by_category:
            parts_grouped_by_category[category_name] = []
        parts_grouped_by_category[category_name].append(project_part)
    
    # NOWE: Pobierz wszystkie modele krzeseł
    chair_models = ChairModel.query.order_by(ChairModel.name).all()
    
    return render_template('production/card.html', 
                          title='Production Card', 
                          project=project,
                          categories=categories,
                          parts_by_category=parts_by_category,
                          project_parts=project_parts,
                          parts_grouped_by_category=parts_grouped_by_category,
                          chair_models=chair_models)  # NOWE: Przekaż modele do szablonu


@production_bp.route('/update-parts/<int:project_id>', methods=['GET', 'POST'])
@login_required
def update_parts(project_id):
    project = Project.query.get_or_404(project_id)
    
    # Manager nie ma dostępu do aktualizacji części
    if current_user.role.name == 'Manager':
        flash('Nie masz dostępu do aktualizacji części.', 'danger')
        return redirect(url_for('project.list'))
    
    # Check if project is approved
    if project.status not in ['approved', 'in_progress']:
        flash('This project is not active for production.', 'warning')
        return redirect(url_for('project.details', id=project.id))
    
    # Create dynamic form with fields for each part
    form = create_part_update_form(project.parts)
    
    if form.validate_on_submit():
        for field in form:
            if field.name.startswith('part_'):
                part_id = int(field.name.split('_')[1])
                project_part = ProjectPart.query.filter_by(project_id=project.id, part_id=part_id).first()
                
                if project_part:
                    # Update received quantity
                    project_part.received_quantity = int(field.data)
                    
                    # If all parts are received, update status
                    if project_part.received_quantity >= project_part.required_quantity:
                        project_part.status = 'received'
                        
                        # Update received date if not already set
                        if not project_part.received_date:
                            project_part.received_date = datetime.utcnow()
        
        # Update project status if all parts are received
        project_parts = ProjectPart.query.filter_by(project_id=project.id).all()
        if all(part.status == 'received' for part in project_parts):
            project.status = 'completed'
            # Notify about project completion
            notify_about_project_completion(project)
        else:
            project.status = 'in_progress'
        
        db.session.commit()
        
        flash('Parts quantities have been updated.', 'success')
        return redirect(url_for('production.card', project_id=project.id))
    
    # Populate form with current values
    project_parts = ProjectPart.query.filter_by(project_id=project.id).all()
    for part in project_parts:
        field_name = f'part_{part.part_id}'
        if hasattr(form, field_name):
            getattr(form, field_name).data = part.received_quantity
    
    return render_template('production/update_parts.html', 
                          title='Update Parts', 
                          project=project,
                          form=form)


@production_bp.route('/order-parts/<int:project_id>', methods=['GET', 'POST'])
@login_required
def order_parts(project_id):
    project = Project.query.get_or_404(project_id)
    
    # Manager nie ma dostępu do zamawiania części
    if current_user.role.name == 'Manager':
        flash('Nie masz dostępu do zamawiania części.', 'danger')
        return redirect(url_for('project.list'))
    
    # Check if project is approved
    if project.status not in ['approved', 'in_progress']:
        flash('This project is not active for production.', 'warning')
        return redirect(url_for('project.details', id=project.id))
    
    form = OrderPartsForm()
    
    # Get list of suppliers from project parts (not from Part model)
    suppliers_query = db.session.query(Supplier).join(
        ProjectPart, ProjectPart.supplier_id == Supplier.id
    ).filter(
        ProjectPart.project_id == project.id,
        ProjectPart.status == 'approved',
        ProjectPart.supplier_id.isnot(None)  # Exclude parts without supplier
    ).distinct()
    
    suppliers = suppliers_query.all()
    
    form.supplier_id.choices = [(0, 'Select Supplier...')] + [(s.id, s.name) for s in suppliers]
    
    if form.validate_on_submit():
        supplier_id = form.supplier_id.data
        supplier = Supplier.query.get(supplier_id)
        
        # Get all parts from this supplier in the project
        parts_to_order = ProjectPart.query.filter(
            ProjectPart.project_id == project.id,
            ProjectPart.status == 'approved',
            ProjectPart.supplier_id == supplier_id
        ).all()
        
        if not parts_to_order:
            flash('No parts to order from this supplier.', 'warning')
            return redirect(url_for('production.order_parts', project_id=project.id))
        
        # Update parts status to ordered
        for part in parts_to_order:
            part.status = 'ordered'
            part.order_date = datetime.utcnow()
        
        db.session.commit()
        
        # Log the order
        email_log = EmailLog(
            recipient=supplier.email,
            subject=f'Zamówienie części - {project.name} - {project.deadline.strftime("%d.%m.%Y")}',
            body='Zamówienie zostało wysłane przez Gmail',
            sent_by=current_user.id
        )
        db.session.add(email_log)
        db.session.commit()
        
        # Notify about part order
        notify_about_part_order(project, supplier)
        
        flash(f'Części zostały oznaczone jako zamówione u dostawcy {supplier.name}.', 'success')
        return redirect(url_for('production.card', project_id=project.id))
    
    return render_template('production/order_parts.html',
                          title='Order Parts',
                          project=project,
                          form=form,
                          suppliers=suppliers)


@production_bp.route('/parts-by-supplier/<int:project_id>/<int:supplier_id>')
@login_required
def parts_by_supplier(project_id, supplier_id):
    """API endpoint to get parts from a specific supplier for a project"""
    
    # Manager nie ma dostępu
    if current_user.role.name == 'Manager':
        return jsonify({'error': 'Brak dostępu'}), 403
    
    # Get parts from ProjectPart with specific supplier
    parts = ProjectPart.query.filter(
        ProjectPart.project_id == project_id,
        ProjectPart.status == 'approved',
        ProjectPart.supplier_id == supplier_id
    ).all()
    
    parts_data = [{
        'id': part.id,
        'name': part.part.name,
        'required_quantity': part.required_quantity,
        'notes': part.notes
    } for part in parts]
    
    return jsonify(parts_data)


@production_bp.route('/mark-part-received/<int:project_part_id>', methods=['POST'])
@login_required
def mark_part_received(project_part_id):
    """API endpoint to mark a part as received"""
    project_part = ProjectPart.query.get_or_404(project_part_id)
    
    # Manager nie ma dostępu
    if current_user.role.name == 'Manager':
        return jsonify({'success': False, 'message': 'Brak dostępu'}), 403
    
    quantity = request.form.get('quantity', type=int)
    if quantity is None:
        return jsonify({'success': False, 'message': 'Invalid quantity'}), 400
    
    project_part.received_quantity = quantity
    
    if quantity >= project_part.required_quantity:
        project_part.status = 'received'
        project_part.received_date = datetime.utcnow()
    
    db.session.commit()
    
    # Check if all parts are received
    project = Project.query.get(project_part.project_id)
    project_parts = ProjectPart.query.filter_by(project_id=project.id).all()
    if all(part.status == 'received' for part in project_parts):
        project.status = 'completed'
        # Notify about project completion
        notify_about_project_completion(project)
        db.session.commit()
    
    return jsonify({
        'success': True,
        'completion_percentage': project_part.completion_percentage(),
        'project_completion': project.completion_percentage()
    })


@production_bp.route('/add_part/<int:project_id>', methods=['GET', 'POST'])
@production_bp.route('/add_part/<int:project_id>/<int:category_id>', methods=['GET', 'POST'])
@login_required
def add_part(project_id, category_id=None):
    project = Project.query.get_or_404(project_id)
    
    # Manager nie ma dostępu do dodawania części
    if current_user.role.name == 'Manager':
        flash('Nie masz dostępu do zarządzania częściami.', 'danger')
        return redirect(url_for('project.list'))
    
    # Check if project is in a state that can be modified
    if project.status not in ['approved', 'in_progress']:
        flash('Części można dodawać tylko do zatwierdzonych projektów lub projektów w trakcie realizacji.', 'warning')
        return redirect(url_for('production.card', project_id=project.id))
    
    form = AddPartForm()
    
    # Get all suppliers for the dropdown
    suppliers = Supplier.query.all()
    form.supplier_id.choices = [(s.id, s.name) for s in suppliers]
    
    # Get the category if specified
    category = None
    if category_id:
        category = PartCategory.query.get_or_404(category_id)
        parts = Part.query.filter_by(category_id=category_id).all()
        title = f'Dodaj część - {category.name}'
    else:
        parts = Part.query.all()
        title = 'Dodaj część'
    
    form.part_id.choices = [(p.id, p.name) for p in parts]
    
    if form.validate_on_submit():
        # Check if part already exists in project
        existing_part = ProjectPart.query.filter_by(
            project_id=project.id,
            part_id=form.part_id.data
        ).first()
        
        if existing_part:
            # If part exists, update its quantity
            existing_part.required_quantity += form.required_quantity.data
            existing_part.supplier_id = form.supplier_id.data  # Update supplier
            if form.notes.data:
                existing_part.notes = form.notes.data  # Update notes
            flash('Ilość części została zaktualizowana.', 'success')
        else:
            # If part doesn't exist, add it to the project
            project_part = ProjectPart(
                project_id=project.id,
                part_id=form.part_id.data,
                supplier_id=form.supplier_id.data,  # Set supplier
                required_quantity=form.required_quantity.data,
                notes=form.notes.data,  # Set notes
                status='approved'  # Set status to submitted for admin approval
            )
            db.session.add(project_part)
            
            # Notify administrators about new part addition
            admin_users = User.query.join(Role).filter(Role.name == 'Administrator').all()
            for admin in admin_users:
                notification = Notification(
                    user_id=admin.id,
                    message=f'Nowa część została dodana do projektu "{project.name}" i wymaga zatwierdzenia.'
                )
                db.session.add(notification)
            
            flash('Część została dodana do projektu i oczekuje na zatwierdzenie.', 'success')
        
        db.session.commit()
        return redirect(url_for('production.card', project_id=project.id))
    
    # Get all categories for the template
    all_categories = PartCategory.query.all()
    
    return render_template('production/add_part.html', 
                          title=title, 
                          form=form, 
                          project=project,
                          category=category,
                          category_id=category_id,
                          all_categories=all_categories)

@production_bp.route('/edit_part/<int:project_id>/<int:part_id>', methods=['GET', 'POST'])
@login_required
def edit_part(project_id, part_id):
    project = Project.query.get_or_404(project_id)
    project_part = ProjectPart.query.filter_by(project_id=project_id, part_id=part_id).first_or_404()
    
    # Manager nie ma dostępu do edycji części
    if current_user.role.name == 'Manager':
        flash('Nie masz dostępu do edycji części.', 'danger')
        return redirect(url_for('project.list'))
    
    # Check if part can be modified (only if not already approved or completed)
    if project_part.status in ['approved', 'completed']:
        flash('Nie można edytować części, która została już zatwierdzona lub ukończona.', 'warning')
        return redirect(url_for('production.card', project_id=project.id))
    
    form = EditPartForm(obj=project_part)
    
    # Get all suppliers for the dropdown
    suppliers = Supplier.query.all()
    form.supplier_id.choices = [(s.id, s.name) for s in suppliers]
    
    if form.validate_on_submit():
        project_part.supplier_id = form.supplier_id.data
        project_part.required_quantity = form.required_quantity.data
        project_part.notes = form.notes.data
        
        # If part was previously rejected, change status back to submitted
        if project_part.status == 'rejected':
            project_part.status = 'submitted'
            
            # Notify administrators about resubmitted part
            admin_users = User.query.join(Role).filter(Role.name == 'Administrator').all()
            for admin in admin_users:
                notification = Notification(
                    user_id=admin.id,
                    message=f'Część w projekcie "{project.name}" została zaktualizowana i wymaga ponownego zatwierdzenia.'
                )
                db.session.add(notification)
        
        db.session.commit()
        flash('Część została zaktualizowana.', 'success')
        return redirect(url_for('production.card', project_id=project.id))
    
    # Pre-populate form with current values
    if not form.is_submitted():
        form.supplier_id.data = project_part.supplier_id
        form.required_quantity.data = project_part.required_quantity
        form.notes.data = project_part.notes
    
    return render_template('production/edit_part.html', 
                          title='Edytuj część', 
                          form=form, 
                          project=project,
                          project_part=project_part)

@production_bp.route('/delete_part/<int:project_id>/<int:part_id>', methods=['POST'])
@login_required
def delete_part(project_id, part_id):
    project = Project.query.get_or_404(project_id)
    project_part = ProjectPart.query.filter_by(project_id=project_id, part_id=part_id).first_or_404()
    
    # Tylko administrator może usuwać części
    if not current_user.is_administrator():
        flash('Tylko administrator może usuwać części z projektu.', 'danger')
        return redirect(url_for('production.card', project_id=project.id))
    
    # Check if part can be deleted (only if not already approved or completed)
    if project_part.status in ['approved', 'completed']:
        flash('Nie można usunąć części, która została już zatwierdzona lub ukończona.', 'warning')
        return redirect(url_for('production.card', project_id=project.id))
    
    db.session.delete(project_part)
    db.session.commit()
    
    flash('Część została usunięta z projektu.', 'success')
    return redirect(url_for('production.card', project_id=project.id))


@production_bp.route('/parts-by-category/<int:project_id>')
@login_required
def parts_by_category(project_id):
    """API endpoint to get parts grouped by category for a project"""
    project = Project.query.get_or_404(project_id)
    
    # Manager nie ma dostępu
    if current_user.role.name == 'Manager':
        return jsonify({'error': 'Brak dostępu'}), 403
    
    # Get all parts for the project
    project_parts = ProjectPart.query.filter_by(project_id=project_id).all()
    
    # Group parts by category
    parts_by_category = {}
    for project_part in project_parts:
        category_name = project_part.part.category.name
        if category_name not in parts_by_category:
            parts_by_category[category_name] = []
        
        parts_by_category[category_name].append({
            'id': project_part.id,
            'part_id': project_part.part_id,
            'name': project_part.part.name,
            'required_quantity': project_part.required_quantity,
            'received_quantity': project_part.received_quantity,
            'status': project_part.status,
            'completion_percentage': project_part.completion_percentage()
        })
    
    return jsonify(parts_by_category)


@production_bp.route('/add_specific_part/<int:project_id>/<int:part_id>', methods=['GET', 'POST'])
@login_required
def add_specific_part(project_id, part_id):
    project = Project.query.get_or_404(project_id)
    part = Part.query.get_or_404(part_id)
    
    # Manager nie ma dostępu
    if current_user.role.name == 'Manager':
        flash('Nie masz dostępu do zarządzania częściami.', 'danger')
        return redirect(url_for('project.list'))
    
    # Check if project is in a state that can be modified
    if project.status not in ['approved', 'in_progress']:
        flash('Części można dodawać tylko do zatwierdzonych projektów lub projektów w trakcie realizacji.', 'warning')
        return redirect(url_for('production.card', project_id=project.id))
    
    form = EditPartForm()
    
    # WAŻNE: Ustaw choices dla supplier_id
    suppliers = Supplier.query.all()
    form.supplier_id.choices = [(s.id, s.name) for s in suppliers]
    
    # Ustaw domyślną ilość
    if not form.is_submitted():
        form.required_quantity.data = 1
    
    if form.validate_on_submit():
        # Check if part already exists in project
        existing_part = ProjectPart.query.filter_by(
            project_id=project.id,
            part_id=part_id
        ).first()
        
        if existing_part:
            # If part exists, update its quantity
            existing_part.required_quantity += form.required_quantity.data
            existing_part.supplier_id = form.supplier_id.data
            if form.notes.data:
                existing_part.notes = form.notes.data
            flash(f'Ilość części {part.name} została zaktualizowana.', 'success')
        else:
            # If part doesn't exist, add it to the project
            project_part = ProjectPart(
                project_id=project.id,
                part_id=part_id,
                supplier_id=form.supplier_id.data,
                required_quantity=form.required_quantity.data,
                notes=form.notes.data,
                status='approved'  # Set status to submitted for admin approval
            )
            db.session.add(project_part)
            
            # Notify administrators about new part addition
            #admin_users = User.query.join(Role).filter(Role.name == 'Administrator').all()
            #for admin in admin_users:
             #   notification = Notification(
              #      user_id=admin.id,
               #     message=f'Nowa część {part.name} została dodana do projektu "{project.name}" i wymaga zatwierdzenia.'
                #)
                #db.session.add(notification)
            
            flash(f'Część {part.name} została dodana do projektu', 'success')
        
        db.session.commit()
        return redirect(url_for('production.card', project_id=project.id))
    
    return render_template('production/add_specific_part.html', 
                          title=f'Dodaj {part.name}', 
                          form=form, 
                          project=project,
                          part=part)
    
@production_bp.route('/remove_part_from_order/<int:project_id>/<int:part_id>', methods=['POST'])
@login_required
def remove_part_from_order(project_id, part_id):
    project = Project.query.get_or_404(project_id)
    project_part = ProjectPart.query.filter_by(project_id=project_id, part_id=part_id).first_or_404()
    
    # Tylko administrator może usuwać części z zamówienia
    if not current_user.is_administrator():
        flash('Tylko administrator może usuwać części z zamówienia.', 'danger')
        return redirect(url_for('production.card', project_id=project.id))
    
    # Check if part can be removed from order (only if not already received or completed)
    if project_part.status in ['received', 'completed']:
        flash('Nie można usunąć części, która została już odebrana lub ukończona.', 'warning')
        return redirect(url_for('production.card', project_id=project.id))
    
    # Reset the part status to 'approved' if it was 'ordered'
    if project_part.status == 'ordered':
        project_part.status = 'approved'
        project_part.order_date = None
        db.session.commit()
        flash('Część została usunięta z zamówienia i jest teraz dostępna do ponownego zamówienia.', 'success')
    else:
        flash('Część nie była zamówiona.', 'warning')
    
    return redirect(url_for('production.card', project_id=project.id))

# Dodaj nowe funkcje po istniejących

@production_bp.route('/card/<int:project_id>/manual-parts')
@login_required
def manual_parts_list(project_id):
    """Lista ręcznie dodanych części"""
    project = Project.query.get_or_404(project_id)
    
    # Manager nie ma dostępu
    if current_user.role.name == 'Manager':
        flash('Nie masz dostępu do karty produkcyjnej.', 'danger')
        return redirect(url_for('project.list'))
    
    manual_parts = ProjectManualPart.query.filter_by(project_id=project_id).all()
    
    # Dodaj informacje o twórcach części
    for part in manual_parts:
        if part.created_by:
            creator = User.query.get(part.created_by)
            part.creator_name = creator.username if creator else 'Nieznany'
        else:
            part.creator_name = 'System'
    
    # Grupuj części według kategorii
    parts_by_category = {}
    for part in manual_parts:
        category = part.category or 'Bez kategorii'
        if category not in parts_by_category:
            parts_by_category[category] = []
        parts_by_category[category].append(part)
    
    return render_template('production/manual_parts_list.html',
                          title='Ręczne części',
                          project=project,
                          manual_parts=manual_parts,
                          parts_by_category=parts_by_category)


@production_bp.route('/card/<int:project_id>/add-manual-part', methods=['GET', 'POST'])
@login_required
def add_manual_part(project_id):
    """Dodaj część ręcznie"""
    project = Project.query.get_or_404(project_id)
    
    if current_user.role.name == 'Manager':
        flash('Nie masz dostępu do zarządzania częściami.', 'danger')
        return redirect(url_for('project.list'))
    
    form = ManualPartForm()
    
    if form.validate_on_submit():
        manual_part = ProjectManualPart(
            project_id=project.id,
            part_name=form.part_name.data,
            category=form.category.data,
            element=form.element.data,  # NOWE
            supplier_name=form.supplier_name.data,
            required_quantity=form.required_quantity.data,
            unit_price=float(form.unit_price.data) if form.unit_price.data else None,
            notes=form.notes.data,
            status='approved',
            created_by=current_user.id
        )
        
        db.session.add(manual_part)
        db.session.commit()
        
        # Powiadom administratorów
        admin_users = User.query.join(Role).filter(Role.name == 'Administrator').all()
        for admin in admin_users:
            notification = Notification(
                user_id=admin.id,
                message=f'Nowa część "{manual_part.part_name}" została dodana ręcznie do projektu "{project.name}" i wymaga zatwierdzenia.'
            )
            db.session.add(notification)
        
        db.session.commit()
        
        flash('Część została dodana i oczekuje na zatwierdzenie.', 'success')
        return redirect(url_for('production.card', project_id=project.id))
    
    return render_template('production/add_manual_part.html',
                          title='Dodaj część ręcznie',
                          form=form,
                          project=project)


@production_bp.route('/card/<int:project_id>/edit-manual-part/<int:part_id>', methods=['GET', 'POST'])
@login_required
def edit_manual_part(project_id, part_id):
    """Edytuj ręcznie dodaną część"""
    project = Project.query.get_or_404(project_id)
    manual_part = ProjectManualPart.query.get_or_404(part_id)
    
    if current_user.role.name == 'Manager':
        flash('Nie masz dostępu do edycji części.', 'danger')
        return redirect(url_for('project.list'))
    
    if manual_part.project_id != project_id:
        flash('Nieprawidłowa część.', 'danger')
        return redirect(url_for('production.parts_inventory', project_id=project_id))
    
    form = EditManualPartForm(obj=manual_part)
    
    if form.validate_on_submit():
        manual_part.part_name = form.part_name.data
        manual_part.category = form.category.data
        manual_part.element = form.element.data  # NOWE
        manual_part.supplier_name = form.supplier_name.data
        manual_part.required_quantity = form.required_quantity.data
        manual_part.unit_price = float(form.unit_price.data) if form.unit_price.data else None
        manual_part.notes = form.notes.data
        
        if manual_part.status == 'rejected':
            manual_part.status = 'submitted'
            
            admin_users = User.query.join(Role).filter(Role.name == 'Administrator').all()
            for admin in admin_users:
                notification = Notification(
                    user_id=admin.id,
                    message=f'Część "{manual_part.part_name}" w projekcie "{project.name}" została zaktualizowana i wymaga ponownego zatwierdzenia.'
                )
                db.session.add(notification)
        
        db.session.commit()
        flash('Część została zaktualizowana.', 'success')
        return redirect(url_for('production.parts_inventory', project_id=project.id))
    
    return render_template('production/edit_manual_part.html',
                          title='Edytuj część',
                          form=form,
                          project=project,
                          manual_part=manual_part)


@production_bp.route('/card/<int:project_id>/delete-manual-part/<int:part_id>', methods=['POST'])
@login_required
def delete_manual_part(project_id, part_id):
    """Usuń ręcznie dodaną część"""
    project = Project.query.get_or_404(project_id)
    manual_part = ProjectManualPart.query.get_or_404(part_id)
    
    # Tylko administrator może usuwać części
    if not current_user.is_administrator():
        if request.is_json or request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify({'success': False, 'message': 'Tylko administrator może usuwać części'}), 403
        flash('Tylko administrator może usuwać części z projektu.', 'danger')
        return redirect(url_for('production.parts_inventory', project_id=project.id))
    
    # Sprawdź czy część należy do projektu
    if manual_part.project_id != project_id:
        if request.is_json or request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify({'success': False, 'message': 'Nieprawidłowa część'}), 400
        flash('Nieprawidłowa część.', 'danger')
        return redirect(url_for('production.parts_inventory', project_id=project_id))
    
    # Sprawdź czy część może być usunięta
    if manual_part.status in ['ordered', 'received']:
        if request.is_json or request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify({'success': False, 'message': 'Nie można usunąć części która została zamówiona lub otrzymana'}), 400
        flash('Nie można usunąć części, która została zamówiona lub otrzymana.', 'warning')
        return redirect(url_for('production.parts_inventory', project_id=project.id))
    
    db.session.delete(manual_part)
    db.session.commit()
    
    # Jeśli to żądanie AJAX, zwróć JSON
    if request.is_json or request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({'success': True, 'message': 'Część została usunięta'})
    
    flash('Część została usunięta z projektu.', 'success')
    return redirect(url_for('production.parts_inventory', project_id=project.id))


@production_bp.route('/card/<int:project_id>/import-parts-from-specification', methods=['GET', 'POST'])
@login_required
def import_parts_from_specification(project_id):
    """Importuj części ze specyfikacji projektu"""
    project = Project.query.get_or_404(project_id)
    
    # Manager nie ma dostępu
    if current_user.role.name == 'Manager':
        flash('Nie masz dostępu do importowania części.', 'danger')
        return redirect(url_for('project.list'))
    
    # Sprawdź czy projekt ma specyfikację części
    if not project.configuration or not project.configuration.manual_parts_specification:
        flash('Projekt nie ma zdefiniowanej specyfikacji części.', 'warning')
        return redirect(url_for('production.manual_parts_list', project_id=project.id))
    
    form = ImportPartsFromSpecificationForm()
    
    if form.validate_on_submit():
        # Parsuj specyfikację i dodaj części
        specification = project.configuration.manual_parts_specification
        lines = specification.strip().split('\n')
        
        imported_count = 0
        for line in lines:
            line = line.strip()
            if not line or line.startswith('#'):  # Pomiń puste linie i komentarze
                continue
            
            # Próbuj wyodrębnić nazwę i ilość
            # Format oczekiwany: "- Nazwa części - X szt."
            if ' - ' in line:
                parts = line.split(' - ')
                if len(parts) >= 2:
                    part_name = parts[0].strip().lstrip('-').strip()
                    quantity_str = parts[-1].strip()
                    
                    # Wyodrębnij liczbę z tekstu
                    import re
                    quantity_match = re.search(r'(\d+)', quantity_str)
                    if quantity_match:
                        quantity = int(quantity_match.group(1))
                    else:
                        quantity = 1
                    
                    # Określ kategorię na podstawie nazwy
                    category = 'Inne'
                    if any(word in part_name.lower() for word in ['rama', 'stal', 'metal', 'śrub', 'podkład']):
                        category = 'Metal'
                    elif any(word in part_name.lower() for word in ['piank', 'gąbk', 'wypeł']):
                        category = 'Pianka'
                    elif any(word in part_name.lower() for word in ['drew', 'sklejk', 'płyt']):
                        category = 'Drewno'
                    elif any(word in part_name.lower() for word in ['tkanin', 'materi', 'obici']):
                        category = 'Tkanina'
                    
                    # Sprawdź czy część już nie istnieje
                    existing_part = ProjectManualPart.query.filter_by(
                        project_id=project.id,
                        part_name=part_name
                    ).first()
                    
                    if not existing_part:
                        manual_part = ProjectManualPart(
                            project_id=project.id,
                            part_name=part_name,
                            category=category,
                            required_quantity=quantity,
                            status='submitted',
                            created_by=current_user.id
                        )
                        db.session.add(manual_part)
                        imported_count += 1
        
        if imported_count > 0:
            db.session.commit()
            
            # Powiadom administratorów
            admin_users = User.query.join(Role).filter(Role.name == 'Administrator').all()
            for admin in admin_users:
                notification = Notification(
                    user_id=admin.id,
                    message=f'{imported_count} części zostało zaimportowanych ze specyfikacji projektu "{project.name}" i wymaga zatwierdzenia.'
                )
                db.session.add(notification)
            
            db.session.commit()
            
            flash(f'Zaimportowano {imported_count} części ze specyfikacji.', 'success')
        else:
            flash('Nie znaleziono części do zaimportowania lub wszystkie części już istnieją.', 'warning')
        
        return redirect(url_for('production.manual_parts_list', project_id=project.id))
    
    return render_template('production/import_parts_from_specification.html',
                          title='Import części ze specyfikacji',
                          form=form,
                          project=project,
                          specification=project.configuration.manual_parts_specification)


@production_bp.route('/card/<int:project_id>/update-manual-parts', methods=['GET', 'POST'])
@login_required
def update_manual_parts(project_id):
    """Aktualizuj otrzymane ilości ręcznych części"""
    project = Project.query.get_or_404(project_id)
    
    # Manager nie ma dostępu
    if current_user.role.name == 'Manager':
        flash('Nie masz dostępu do aktualizacji części.', 'danger')
        return redirect(url_for('project.list'))
    
    # Pobierz tylko zatwierdzone części
    manual_parts = ProjectManualPart.query.filter_by(
        project_id=project_id,
        status='approved'
    ).all()
    
    if not manual_parts:
        flash('Brak zatwierdzonych części do aktualizacji.', 'warning')
        return redirect(url_for('production.manual_parts_list', project_id=project.id))
    
    # Utwórz dynamiczny formularz
    form = create_manual_part_update_form(manual_parts)
    
    if form.validate_on_submit():
        for part in manual_parts:
            field_name = f'manual_part_{part.id}'
            if hasattr(form, field_name):
                received_quantity = getattr(form, field_name).data
                part.received_quantity = received_quantity
                
                # Jeśli wszystkie części otrzymane, zmień status
                if part.received_quantity >= part.required_quantity:
                    part.status = 'received'
                    if not part.received_date:
                        part.received_date = datetime.utcnow()
        
        db.session.commit()
        
        # Sprawdź czy wszystkie części są otrzymane
        all_parts_received = all(
            part.status == 'received' 
            for part in ProjectManualPart.query.filter_by(project_id=project_id).all()
        )
        
        if all_parts_received:
            # Sprawdź też zwykłe części
            regular_parts_received = all(
                part.status == 'received' 
                for part in ProjectPart.query.filter_by(project_id=project_id).all()
            )
            
            if regular_parts_received:
                project.status = 'completed'
                notify_about_project_completion(project)
                db.session.commit()
        
        flash('Ilości części zostały zaktualizowane.', 'success')
        return redirect(url_for('production.manual_parts_list', project_id=project.id))
    
    return render_template('production/update_manual_parts.html',
                          title='Aktualizuj otrzymane części',
                          project=project,
                          form=form,
                          manual_parts=manual_parts)


@production_bp.route('/card/<int:project_id>/order-manual-parts', methods=['GET', 'POST'])
@login_required
def order_manual_parts(project_id):
    """Zamów ręczne części"""
    project = Project.query.get_or_404(project_id)
    
    # Manager nie ma dostępu
    if current_user.role.name == 'Manager':
        flash('Nie masz dostępu do zamawiania części.', 'danger')
        return redirect(url_for('project.list'))
    
    # Pobierz zatwierdzone części pogrupowane według dostawcy
    approved_parts = ProjectManualPart.query.filter_by(
        project_id=project_id,
        status='approved'
    ).all()
    
    # Grupuj części według dostawcy
    parts_by_supplier = {}
    for part in approved_parts:
        supplier = part.supplier_name or 'Bez dostawcy'
        if supplier not in parts_by_supplier:
            parts_by_supplier[supplier] = []
        parts_by_supplier[supplier].append(part)
    
    if request.method == 'POST':
        supplier_name = request.form.get('supplier_name')
        selected_part_ids = request.form.getlist('selected_parts')
        
        if supplier_name and selected_part_ids:
            # Oznacz wybrane części jako zamówione
            parts_to_order = ProjectManualPart.query.filter(
                ProjectManualPart.id.in_(selected_part_ids),
                ProjectManualPart.project_id == project_id,
                ProjectManualPart.status == 'approved'
            ).all()
            
            for part in parts_to_order:
                part.status = 'ordered'
                part.order_date = datetime.utcnow()
            
            db.session.commit()
            
            # Log zamówienia
            email_log = EmailLog(
                recipient=supplier_name,
                subject=f'Zamówienie części - {project.name} - {project.deadline.strftime("%d.%m.%Y")}',
                body='Zamówienie ręcznych części',
                sent_by=current_user.id
            )
            db.session.add(email_log)
            db.session.commit()
            
            flash(f'Części zostały oznaczone jako zamówione u dostawcy {supplier_name}.', 'success')
            return redirect(url_for('production.manual_parts_list', project_id=project.id))
    
    return render_template('production/order_manual_parts.html',
                          title='Zamów części',
                          project=project,
                          parts_by_supplier=parts_by_supplier)

# Dodaj tę funkcję do pliku app/routes/production.py
# Umieść ją przed ostatnią funkcją mark_manual_part_received

@production_bp.route('/mark-parts-ordered/<int:project_id>', methods=['POST'])
@login_required
def mark_parts_ordered(project_id):
    """Mark parts as ordered for a specific supplier"""
    project = Project.query.get_or_404(project_id)
    
    # Manager nie ma dostępu
    if current_user.role.name == 'Manager':
        return jsonify({'success': False, 'message': 'Brak dostępu'}), 403
    
    try:
        data = request.get_json()
        supplier_name = data.get('supplier_name')
        
        if not supplier_name:
            return jsonify({'success': False, 'message': 'Brak nazwy dostawcy'}), 400
        
        # Find all approved parts from this supplier
        parts_to_order = []
        for project_part in project.parts:
            if project_part.status == 'approved':
                supplier = project_part.supplier or project_part.part.supplier
                if supplier and supplier.name == supplier_name:
                    parts_to_order.append(project_part)
        
        if not parts_to_order:
            return jsonify({'success': False, 'message': 'Brak części do zamówienia u tego dostawcy'}), 400
        
        # Mark parts as ordered
        for part in parts_to_order:
            part.status = 'ordered'
            part.order_date = datetime.utcnow()
        
        # Log the order
        supplier = parts_to_order[0].supplier or parts_to_order[0].part.supplier
        email_log = EmailLog(
            recipient=supplier.email,
            subject=f'Zamówienie części - {project.name} - {project.deadline.strftime("%d.%m.%Y")}',
            body=f'Zamówienie wysłane przez Gmail dla {len(parts_to_order)} części',
            sent_by=current_user.id
        )
        db.session.add(email_log)
        
        # Create notification
        notify_about_part_order(project, supplier)
        
        db.session.commit()
        
        return jsonify({
            'success': True, 
            'message': f'Oznaczono {len(parts_to_order)} części jako zamówione',
            'parts_count': len(parts_to_order)
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500
    
    
    
    
    
@production_bp.route('/mark-manual-part-received/<int:part_id>', methods=['POST'])
@login_required
def mark_manual_part_received(part_id):
    """Oznacz ręczną część jako otrzymaną"""
    manual_part = ProjectManualPart.query.get_or_404(part_id)
    
    # Manager nie ma dostępu
    if current_user.role.name == 'Manager':
        return jsonify({'success': False, 'message': 'Brak dostępu'}), 403
    
    quantity = request.form.get('quantity', type=int)
    if quantity is None:
        return jsonify({'success': False, 'message': 'Nieprawidłowa ilość'}), 400
    
    manual_part.received_quantity = quantity
    
    if quantity >= manual_part.required_quantity:
        manual_part.status = 'received'
        manual_part.received_date = datetime.utcnow()
    
    db.session.commit()
    
    # Sprawdź postęp projektu
    project = Project.query.get(manual_part.project_id)
    
    # Oblicz postęp dla ręcznych części
    manual_parts = ProjectManualPart.query.filter_by(project_id=project.id).all()
    manual_total_required = sum([part.required_quantity for part in manual_parts])
    manual_total_received = sum([part.received_quantity for part in manual_parts])
    manual_completion = int((manual_total_received / manual_total_required * 100)) if manual_total_required > 0 else 0
    
    return jsonify({
        'success': True,
        'completion_percentage': manual_part.completion_percentage(),
        'project_manual_completion': manual_completion
    })
    
    # Brakujące endpointy dla card.html
@production_bp.route('/update-manual-part-quantity/<int:part_id>', methods=['POST'])
@login_required
def update_manual_part_quantity(part_id):
    """Aktualizacja ilości dla ręcznych części"""
    manual_part = ProjectManualPart.query.get_or_404(part_id)
    
    if current_user.role.name == 'Manager':
        return jsonify({'success': False, 'message': 'Brak dostępu'}), 403
    
    data = request.get_json()
    field = data.get('field')
    value = data.get('value', 0)
    
    try:
        if field == 'ordered':
            # Sprawdź czy tabela ma kolumnę ordered_quantity
            if hasattr(manual_part, 'ordered_quantity'):
                manual_part.ordered_quantity = value
            else:
                # Jeśli nie ma kolumny, zapisz wartość w bazie jako JSON w kolumnie notes
                # lub stwórz tymczasowy słownik
                if not hasattr(manual_part, '_temp_ordered_quantity'):
                    manual_part._temp_ordered_quantity = value
                # Alternatywnie: zapisz w notes jako JSON
                import json
                if manual_part.notes:
                    try:
                        notes_data = json.loads(manual_part.notes)
                        if not isinstance(notes_data, dict):
                            notes_data = {'text': manual_part.notes, 'ordered_quantity': value}
                    except:
                        notes_data = {'text': manual_part.notes, 'ordered_quantity': value}
                else:
                    notes_data = {'ordered_quantity': value}
                notes_data['ordered_quantity'] = value
                manual_part.notes = json.dumps(notes_data)
                
        elif field == 'received':
            manual_part.received_quantity = value
            if value >= manual_part.required_quantity:
                manual_part.status = 'received'
                manual_part.received_date = datetime.utcnow()
            elif value > 0 and manual_part.status == 'approved':
                manual_part.status = 'ordered'
        
        db.session.commit()
        
        # Oblicz procenty
        order_percentage = 0
        if hasattr(manual_part, 'ordered_quantity'):
            order_percentage = int((manual_part.ordered_quantity or 0) / manual_part.required_quantity * 100) if manual_part.required_quantity > 0 else 0
        else:
            # Odczytaj z notes
            try:
                import json
                if manual_part.notes:
                    notes_data = json.loads(manual_part.notes)
                    if isinstance(notes_data, dict) and 'ordered_quantity' in notes_data:
                        order_percentage = int((notes_data['ordered_quantity'] or 0) / manual_part.required_quantity * 100) if manual_part.required_quantity > 0 else 0
            except:
                pass
            
            # Jeśli status to ordered lub received, uznaj że 100% jest zamówione
            if manual_part.status in ['ordered', 'received']:
                order_percentage = 100
        
        receive_percentage = manual_part.completion_percentage()
        
        return jsonify({
            'success': True,
            'order_percentage': order_percentage,
            'receive_percentage': receive_percentage
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@production_bp.route('/update-part-quantity/<int:part_id>', methods=['POST'])
@login_required
def update_part_quantity(part_id):
    """Aktualizacja ilości dla standardowych części"""
    project_part = ProjectPart.query.get_or_404(part_id)
    
    if current_user.role.name == 'Manager':
        return jsonify({'success': False, 'message': 'Brak dostępu'}), 403
    
    data = request.get_json()
    field = data.get('field')
    value = data.get('value', 0)
    
    try:
        if field == 'ordered':
            # Sprawdź czy tabela ma kolumnę ordered_quantity
            if hasattr(project_part, 'ordered_quantity'):
                project_part.ordered_quantity = value
            else:
                # Jeśli nie ma kolumny, zapisz wartość w bazie jako JSON w kolumnie notes
                import json
                if project_part.notes:
                    try:
                        notes_data = json.loads(project_part.notes)
                        if not isinstance(notes_data, dict):
                            notes_data = {'text': project_part.notes, 'ordered_quantity': value}
                    except:
                        notes_data = {'text': project_part.notes, 'ordered_quantity': value}
                else:
                    notes_data = {'ordered_quantity': value}
                notes_data['ordered_quantity'] = value
                project_part.notes = json.dumps(notes_data)
                
        elif field == 'received':
            project_part.received_quantity = value
            if value >= project_part.required_quantity:
                project_part.status = 'received'
                project_part.received_date = datetime.utcnow()
            elif value > 0 and project_part.status == 'approved':
                project_part.status = 'ordered'
        
        db.session.commit()
        
        # Oblicz procenty
        order_percentage = 0
        if hasattr(project_part, 'ordered_quantity'):
            order_percentage = int((project_part.ordered_quantity or 0) / project_part.required_quantity * 100) if project_part.required_quantity > 0 else 0
        else:
            # Odczytaj z notes
            try:
                import json
                if project_part.notes:
                    notes_data = json.loads(project_part.notes)
                    if isinstance(notes_data, dict) and 'ordered_quantity' in notes_data:
                        order_percentage = int((notes_data['ordered_quantity'] or 0) / project_part.required_quantity * 100) if project_part.required_quantity > 0 else 0
            except:
                pass
            
            # Jeśli status to ordered lub received, uznaj że 100% jest zamówione
            if project_part.status in ['ordered', 'received']:
                order_percentage = 100
        
        receive_percentage = project_part.completion_percentage()
        
        return jsonify({
            'success': True,
            'order_percentage': order_percentage,
            'receive_percentage': receive_percentage
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


# Dodaj też tę pomocniczą funkcję do odczytu ordered_quantity
def get_ordered_quantity(part):
    """Pomocnicza funkcja do odczytu ordered_quantity z różnych źródeł"""
    if hasattr(part, 'ordered_quantity'):
        return part.ordered_quantity or 0
    
    # Spróbuj odczytać z notes
    try:
        import json
        if part.notes:
            notes_data = json.loads(part.notes)
            if isinstance(notes_data, dict) and 'ordered_quantity' in notes_data:
                return notes_data['ordered_quantity']
    except:
        pass
    
    # Jeśli status to ordered lub received, zwróć required_quantity
    if part.status in ['ordered', 'received']:
        return part.required_quantity
    
    return 0


@production_bp.route('/update-manual-part-status/<int:part_id>', methods=['POST'])
@login_required
def update_manual_part_status(part_id):
    """Aktualizacja statusu ręcznej części"""
    manual_part = ProjectManualPart.query.get_or_404(part_id)
    
    if current_user.role.name == 'Manager':
        return jsonify({'success': False, 'message': 'Brak dostępu'}), 403
    
    data = request.get_json()
    status = data.get('status')
    
    if status in ['ordered', 'received']:
        manual_part.status = status
        if status == 'ordered':
            manual_part.order_date = datetime.utcnow()
            # Ustaw ordered_quantity jeśli pole istnieje
            if hasattr(manual_part, 'ordered_quantity'):
                manual_part.ordered_quantity = manual_part.required_quantity
        elif status == 'received':
            manual_part.received_date = datetime.utcnow()
            manual_part.received_quantity = manual_part.required_quantity
        
        db.session.commit()
        
        # Mapowanie statusów na kolory
        status_colors = {
            'submitted': 'secondary',
            'approved': 'info',
            'ordered': 'warning',
            'received': 'success',
            'rejected': 'danger'
        }
        
        return jsonify({
            'success': True,
            'status_display': manual_part.get_status_display(),
            'status_color': status_colors.get(status, 'secondary')
        })
    
    return jsonify({'success': False, 'message': 'Nieprawidłowy status'})


@production_bp.route('/update-part-status/<int:part_id>', methods=['POST'])
@login_required
def update_part_status(part_id):
    """Aktualizacja statusu standardowej części"""
    project_part = ProjectPart.query.get_or_404(part_id)
    
    if current_user.role.name == 'Manager':
        return jsonify({'success': False, 'message': 'Brak dostępu'}), 403
    
    data = request.get_json()
    status = data.get('status')
    
    if status in ['ordered', 'received']:
        project_part.status = status
        if status == 'ordered':
            project_part.order_date = datetime.utcnow()
            # Ustaw ordered_quantity jeśli pole istnieje
            if hasattr(project_part, 'ordered_quantity'):
                project_part.ordered_quantity = project_part.required_quantity
        elif status == 'received':
            project_part.received_date = datetime.utcnow()
            project_part.received_quantity = project_part.required_quantity
        
        db.session.commit()
        
        # Mapowanie statusów na kolory
        status_colors = {
            'submitted': 'secondary',
            'approved': 'info',
            'ordered': 'warning',
            'received': 'success',
            'rejected': 'danger'
        }
        
        return jsonify({
            'success': True,
            'status_display': project_part.get_status_display(),
            'status_color': status_colors.get(status, 'secondary')
        })
    
    return jsonify({'success': False, 'message': 'Nieprawidłowy status'})

# Dodaj ten endpoint do production.py

@production_bp.route('/assign-chair-model/<int:project_id>', methods=['POST'])
@login_required
def assign_chair_model(project_id):
    """Przypisz model krzesła do projektu"""
    project = Project.query.get_or_404(project_id)
    
    # Sprawdź uprawnienia - tylko administrator lub twórca projektu
    if not current_user.is_administrator() and project.created_by != current_user.id:
        flash('Nie masz uprawnień do edycji tego projektu.', 'danger')
        return redirect(url_for('production.card', project_id=project_id))
    
    model_id = request.form.get('model_id')
    
    if not model_id:
        flash('Musisz wybrać model krzesła.', 'warning')
        return redirect(url_for('production.card', project_id=project_id))
    
    # Sprawdź czy model istnieje
    chair_model = ChairModel.query.get(model_id)
    if not chair_model:
        flash('Wybrany model krzesła nie istnieje.', 'danger')
        return redirect(url_for('production.card', project_id=project_id))
    
    # Przypisz model do projektu
    project.model_id = model_id
    
    # Jeśli projekt nie ma jeszcze części, możemy automatycznie dodać części z modelu
    if project.parts.count() == 0 and request.form.get('auto_add_parts') == 'on':
        # Dodaj części z modelu
        for model_part in chair_model.parts:
            project_part = ProjectPart(
                project_id=project.id,
                part_id=model_part.part_id,
                required_quantity=model_part.quantity_per_chair * project.quantity,
                status='approved' if current_user.is_administrator() else 'submitted'
            )
            db.session.add(project_part)
    
    db.session.commit()
    
    flash(f'Model "{chair_model.name}" został przypisany do projektu.', 'success')
    
    # Jeśli harmonogram był wymagany, przekieruj tam
    if request.form.get('return_to') == 'schedule':
        return redirect(url_for('timeline.project_schedule', project_id=project_id))
    
    return redirect(url_for('production.card', project_id=project_id))


# Dodaj też endpoint API do pobierania szczegółów modelu
@production_bp.route('/api/chair-model/<int:model_id>/details')
@login_required
def get_chair_model_details(model_id):
    """Pobierz szczegóły modelu krzesła (API)"""
    chair_model = ChairModel.query.get_or_404(model_id)
    
    parts_data = []
    for model_part in chair_model.parts:
        parts_data.append({
            'name': model_part.part.name,
            'quantity': model_part.quantity_per_chair,
            'category': model_part.part.category.name if model_part.part.category else 'Bez kategorii'
        })
    
    return jsonify({
        'id': chair_model.id,
        'name': chair_model.name,
        'description': chair_model.description,
        'parts': parts_data
    })
    
    
    # Dodaj ten endpoint do production.py

@production_bp.route('/import-parts-from-model/<int:project_id>')
@login_required
def import_parts_from_model(project_id):
    """Importuj części z modelu krzesła do projektu"""
    project = Project.query.get_or_404(project_id)
    
    # Tylko administrator może importować części
    if not current_user.is_administrator():
        flash('Tylko administrator może importować części z modelu.', 'danger')
        return redirect(url_for('production.card', project_id=project_id))
    
    # Sprawdź czy projekt ma model
    if not project.model_id:
        flash('Projekt musi mieć przypisany model krzesła.', 'warning')
        return redirect(url_for('production.card', project_id=project_id))
    
    # Sprawdź czy projekt ma już części
    if project.parts.count() > 0:
        flash('Projekt ma już dodane części. Usuń je najpierw, aby zaimportować z modelu.', 'warning')
        return redirect(url_for('production.card', project_id=project_id))
    
    # Importuj części z modelu
    imported_count = 0
    for model_part in project.chair_model.parts:
        project_part = ProjectPart(
            project_id=project.id,
            part_id=model_part.part_id,
            required_quantity=model_part.quantity_per_chair * project.quantity,
            status='approved'  # Automatycznie zatwierdzone przez administratora
        )
        db.session.add(project_part)
        imported_count += 1
    
    db.session.commit()
    
    flash(f'Zaimportowano {imported_count} części z modelu "{project.chair_model.name}".', 'success')
    return redirect(url_for('production.card', project_id=project_id))


@production_bp.route('/card/<int:project_id>/parts-inventory')
@login_required
def parts_inventory(project_id):
    """Kompletny spis części projektu"""
    project = Project.query.get_or_404(project_id)
    
    # Manager nie ma dostępu
    if current_user.role.name == 'Manager':
        flash('Nie masz dostępu do spisu części.', 'danger')
        return redirect(url_for('project.list'))
    
    # Pobierz części standardowe (z katalogu)
    standard_parts = ProjectPart.query.filter_by(project_id=project_id).all()
    
    # Pobierz części ręczne
    manual_parts = ProjectManualPart.query.filter_by(project_id=project_id).all()
    
    # Grupuj części standardowe według kategorii
    standard_parts_by_category = {}
    for part in standard_parts:
        category = part.part.category.name if part.part.category else 'Bez kategorii'
        if category not in standard_parts_by_category:
            standard_parts_by_category[category] = []
        standard_parts_by_category[category].append(part)
    
    # Grupuj części ręczne według elementu
    parts_by_element = {}
    for part in manual_parts:
        element = part.element or 'inne'
        if element not in parts_by_element:
            parts_by_element[element] = []
        parts_by_element[element].append(part)
    
    # Sortuj elementy w określonej kolejności
    element_order = ['oparcie', 'siedzisko', 'noga', 'dodatki', 'inne']
    parts_by_element = {k: parts_by_element[k] for k in element_order if k in parts_by_element}
    
    # Grupuj części ręczne według kategorii
    manual_parts_by_category = {}
    for part in manual_parts:
        category = part.category or 'Bez kategorii'
        if category not in manual_parts_by_category:
            manual_parts_by_category[category] = []
        manual_parts_by_category[category].append(part)
    
    # Oblicz statystyki
    total_standard_parts = len(standard_parts)
    total_manual_parts = len(manual_parts)
    total_parts = total_standard_parts + total_manual_parts
    
    # Oblicz wartości
    standard_parts_value = sum(
        part.get_total_cost() or 0 
        for part in standard_parts 
        if part.get_price()
    )
    manual_parts_value = sum(
        part.get_total_cost() 
        for part in manual_parts 
        if part.unit_price
    )
    total_value = standard_parts_value + manual_parts_value
    
    return render_template('production/parts_inventory_complete.html',
                          title='Kompletny spis części',
                          project=project,
                          standard_parts=standard_parts,
                          standard_parts_by_category=standard_parts_by_category,
                          manual_parts=manual_parts,
                          parts_by_element=parts_by_element,
                          manual_parts_by_category=manual_parts_by_category,
                          total_standard_parts=total_standard_parts,
                          total_manual_parts=total_manual_parts,
                          total_parts=total_parts,
                          standard_parts_value=standard_parts_value,
                          manual_parts_value=manual_parts_value,
                          total_value=total_value)
    
    
@production_bp.route('/card/<int:project_id>/mark-bulk-as-ordered', methods=['POST'])
@login_required
def mark_bulk_as_ordered(project_id):
    """Oznacz wybrane części jako zamówione"""
    project = Project.query.get_or_404(project_id)
    
    if current_user.role.name == 'Manager':
        return jsonify({'success': False, 'message': 'Brak dostępu'}), 403
    
    data = request.get_json()
    part_ids = data.get('part_ids', [])
    
    if not part_ids:
        return jsonify({'success': False, 'message': 'Nie wybrano części'})
    
    count = 0
    for part_id in part_ids:
        part = ProjectManualPart.query.get(part_id)
        if part and part.project_id == project_id and part.status == 'approved':
            part.status = 'ordered'
            part.order_date = datetime.utcnow()
            part.ordered_quantity = part.required_quantity
            count += 1
    
    db.session.commit()
    
    return jsonify({'success': True, 'count': count})


@production_bp.route('/card/<int:project_id>/generate-bulk-order-pdf', methods=['POST'])
@login_required
def generate_bulk_order_pdf(project_id):
    """Generuj PDF zamówienia zbiorczego"""
    project = Project.query.get_or_404(project_id)
    
    if current_user.role.name == 'Manager':
        flash('Nie masz dostępu do generowania zamówień.', 'danger')
        return redirect(url_for('project.list'))
    
    # Pobierz dane z formularza
    selected_parts_str = request.form.get('selected_parts_input', '')
    selected_part_ids = [int(id) for id in selected_parts_str.split(',') if id]
    
    supplier_name = request.form.get('supplier_name')
    contact_person = request.form.get('contact_person')
    contact_email = request.form.get('contact_email')
    contact_phone = request.form.get('contact_phone')
    delivery_address = request.form.get('delivery_address')
    order_notes = request.form.get('order_notes')
    
    # Pobierz wybrane części
    selected_parts = ProjectManualPart.query.filter(
        ProjectManualPart.id.in_(selected_part_ids),
        ProjectManualPart.project_id == project_id
    ).all()
    
    if not selected_parts:
        flash('Nie wybrano części do zamówienia.', 'warning')
        return redirect(url_for('production.parts_inventory', project_id=project_id))
    
    # Generuj PDF
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=2*cm,
        leftMargin=2*cm,
        topMargin=2*cm,
        bottomMargin=2*cm
    )
    
    # Przygotuj style
    styles = getSampleStyleSheet()
    
    # Nagłówek stylu
    header_style = ParagraphStyle(
        'CustomHeader',
        parent=styles['Heading1'],
        fontSize=20,
        textColor=colors.HexColor('#1a237e'),
        spaceAfter=20,
        alignment=TA_CENTER
    )
    
    elements = []
    
    # Nagłówek dokumentu
    elements.append(Paragraph("ZAMÓWIENIE", header_style))
    elements.append(Spacer(1, 20))
    
    # Informacje o zamówieniu
    order_info = []
    order_info.append(['Data zamówienia:', datetime.now().strftime('%d.%m.%Y')])
    order_info.append(['Projekt:', project.name])
    order_info.append(['Dostawca:', supplier_name])
    if contact_person:
        order_info.append(['Osoba kontaktowa:', contact_person])
    if contact_email:
        order_info.append(['Email:', contact_email])
    if contact_phone:
        order_info.append(['Telefon:', contact_phone])
    
    info_table = Table(order_info, colWidths=[5*cm, 12*cm])
    info_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
    ]))
    
    elements.append(info_table)
    elements.append(Spacer(1, 20))
    
    # Adres dostawy
    if delivery_address:
        elements.append(Paragraph("<b>Adres dostawy:</b>", styles['Normal']))
        elements.append(Paragraph(delivery_address.replace('\n', '<br/>'), styles['Normal']))
        elements.append(Spacer(1, 20))
    
    # Tabela części
    elements.append(Paragraph("<b>Zamawiane części:</b>", styles['Heading2']))
    elements.append(Spacer(1, 10))
    
    # Nagłówki tabeli
    parts_data = [['Lp.', 'Nazwa części', 'Element', 'Ilość', 'Cena jedn.', 'Wartość']]
    
    total_value = 0
    for idx, part in enumerate(selected_parts, 1):
        row = [
            str(idx),
            part.part_name,
            part.get_element_display(),
            str(part.required_quantity),
            f'{part.unit_price:.2f} PLN' if part.unit_price else '-',
            f'{part.get_total_cost():.2f} PLN' if part.unit_price else '-'
        ]
        parts_data.append(row)
        
        if part.unit_price:
            total_value += part.get_total_cost()
        
        # Aktualizuj notatki części z informacją o zamówieniu
        if part.notes:
            part.notes += f'\nZamówiono: {datetime.now().strftime("%d.%m.%Y")} - {supplier_name}'
        else:
            part.notes = f'Zamówiono: {datetime.now().strftime("%d.%m.%Y")} - {supplier_name}'
    
    # Dodaj podsumowanie
    parts_data.append(['', '', '', '', 'RAZEM:', f'{total_value:.2f} PLN'])
    
    parts_table = Table(parts_data, colWidths=[1.5*cm, 7*cm, 3*cm, 2*cm, 3*cm, 3*cm])
    parts_table.setStyle(TableStyle([
        # Nagłówek
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        # Dane
        ('FONTNAME', (0, 1), (-1, -2), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -2), 9),
        ('GRID', (0, 0), (-1, -2), 1, colors.grey),
        ('ALIGN', (0, 0), (0, -1), 'CENTER'),
        ('ALIGN', (3, 0), (5, -1), 'CENTER'),
        # Podsumowanie
        ('FONTNAME', (4, -1), (5, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (4, -1), (5, -1), 11),
        ('BACKGROUND', (4, -1), (5, -1), colors.HexColor('#e3f2fd')),
        ('LINEABOVE', (4, -1), (5, -1), 2, colors.HexColor('#1a237e')),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 8),
        ('TOPPADDING', (0, 1), (-1, -1), 8),
    ]))
    
    elements.append(parts_table)
    
    # Uwagi do zamówienia
    if order_notes:
        elements.append(Spacer(1, 20))
        elements.append(Paragraph("<b>Uwagi:</b>", styles['Normal']))
        elements.append(Paragraph(order_notes.replace('\n', '<br/>'), styles['Normal']))
    
    # Stopka
    elements.append(Spacer(1, 40))
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.grey))
    elements.append(Spacer(1, 10))
    
    footer_text = f"Wygenerowano: {datetime.now().strftime('%d.%m.%Y %H:%M')} przez {current_user.username}"
    elements.append(Paragraph(footer_text, ParagraphStyle(
        'Footer',
        parent=styles['Normal'],
        fontSize=8,
        textColor=colors.grey,
        alignment=TA_CENTER
    )))
    
    # Zapisz zmiany w bazie
    db.session.commit()
    
    # Generuj PDF
    doc.build(elements)
    
    # Przygotuj odpowiedź
    buffer.seek(0)
    response = make_response(buffer.read())
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = f'attachment; filename=zamowienie_{project.id}_{datetime.now().strftime("%Y%m%d_%H%M%S")}.pdf'
    
    # Log zamówienia
    email_log = EmailLog(
        recipient=supplier_name,
        subject=f'Zamówienie części - {project.name}',
        body=f'Zamówienie PDF dla {len(selected_parts)} części',
        sent_by=current_user.id
    )
    db.session.add(email_log)
    db.session.commit()
    
    flash(f'Wygenerowano zamówienie dla {len(selected_parts)} części.', 'success')
    
    return response


@production_bp.route('/global-parts-inventory')
@login_required
def global_parts_inventory():
    """Globalny spis części ręcznych ze wszystkich projektów"""
    # Manager nie ma dostępu
    if current_user.role.name == 'Manager':
        flash('Nie masz dostępu do spisu części.', 'danger')
        return redirect(url_for('project.list'))
    
    # Filtrowanie
    project_id = request.args.get('project_id', type=int)
    element = request.args.get('element')
    category = request.args.get('category')
    supplier = request.args.get('supplier')
    status = request.args.get('status')
    
    # Buduj zapytanie
    query = ProjectManualPart.query
    
    if project_id:
        query = query.filter_by(project_id=project_id)
    if element:
        query = query.filter_by(element=element)
    if category:
        query = query.filter_by(category=category)
    if supplier:
        query = query.filter_by(supplier_name=supplier)
    if status:
        query = query.filter_by(status=status)
    
    # Pobierz części
    manual_parts = query.order_by(ProjectManualPart.created_at.desc()).all()
    
    # Dodaj informacje o projekcie do każdej części
    for part in manual_parts:
        part.project = Project.query.get(part.project_id)
    
    # Pobierz unikalne wartości do filtrów
    all_projects = Project.query.filter_by(status='approved').order_by(Project.name).all()
    all_categories = db.session.query(ProjectManualPart.category).distinct().filter(
        ProjectManualPart.category.isnot(None)
    ).order_by(ProjectManualPart.category).all()
    all_suppliers = db.session.query(ProjectManualPart.supplier_name).distinct().filter(
        ProjectManualPart.supplier_name.isnot(None)
    ).order_by(ProjectManualPart.supplier_name).all()
    
    # Grupuj części według elementu
    parts_by_element = {}
    for part in manual_parts:
        elem = part.element or 'inne'
        if elem not in parts_by_element:
            parts_by_element[elem] = []
        parts_by_element[elem].append(part)
    
    # Sortuj elementy
    element_order = ['oparcie', 'siedzisko', 'noga', 'dodatki', 'inne']
    parts_by_element = {k: parts_by_element[k] for k in element_order if k in parts_by_element}
    
    # Grupuj według kategorii
    parts_by_category = {}
    for part in manual_parts:
        cat = part.category or 'Bez kategorii'
        if cat not in parts_by_category:
            parts_by_category[cat] = []
        parts_by_category[cat].append(part)
    
    # Statystyki
    stats = {
        'total_parts': len(manual_parts),
        'total_value': sum(p.get_total_cost() for p in manual_parts if p.unit_price),
        'pending_parts': len([p for p in manual_parts if p.status == 'pending']),
        'ordered_parts': len([p for p in manual_parts if p.status == 'ordered']),
        'received_parts': len([p for p in manual_parts if p.status == 'received'])
    }
    
    return render_template('production/global_parts_inventory.html',
                          title='Globalny spis części',
                          manual_parts=manual_parts,
                          parts_by_element=parts_by_element,
                          parts_by_category=parts_by_category,
                          all_projects=all_projects,
                          all_categories=[c[0] for c in all_categories],
                          all_suppliers=[s[0] for s in all_suppliers],
                          stats=stats,
                          current_filters={
                              'project_id': project_id,
                              'element': element,
                              'category': category,
                              'supplier': supplier,
                              'status': status
                          })


@production_bp.route('/export-parts-inventory')
@login_required
def export_parts_inventory():
    """Eksport spisu części do różnych formatów"""
    if current_user.role.name == 'Manager':
        flash('Nie masz dostępu do eksportu części.', 'danger')
        return redirect(url_for('project.list'))
    
    # Pobierz format
    export_format = request.args.get('format', 'excel')
    
    # Zastosuj te same filtry co w widoku
    project_id = request.args.get('project_id', type=int)
    element = request.args.get('element')
    category = request.args.get('category')
    supplier = request.args.get('supplier')
    status = request.args.get('status')
    
    # Buduj zapytanie
    query = ProjectManualPart.query
    
    if project_id:
        query = query.filter_by(project_id=project_id)
    if element:
        query = query.filter_by(element=element)
    if category:
        query = query.filter_by(category=category)
    if supplier:
        query = query.filter_by(supplier_name=supplier)
    if status:
        query = query.filter_by(status=status)
    
    # Pobierz części
    manual_parts = query.order_by(ProjectManualPart.created_at.desc()).all()
    
    # Dodaj informacje o projekcie
    for part in manual_parts:
        part.project = Project.query.get(part.project_id)
    
    if export_format == 'excel' and OPENPYXL_AVAILABLE:
        return export_to_excel(manual_parts)
    elif export_format == 'csv':
        return export_to_csv(manual_parts)
    elif export_format == 'pdf':
        return export_to_pdf_inventory(manual_parts)
    else:
        flash('Nieobsługiwany format eksportu lub brak wymaganej biblioteki.', 'danger')
        return redirect(url_for('production.global_parts_inventory'))


def export_to_excel(parts):
    """Eksport do pliku Excel"""
    if not OPENPYXL_AVAILABLE:
        flash('Biblioteka openpyxl nie jest zainstalowana. Zainstaluj ją używając: pip install openpyxl', 'danger')
        return redirect(url_for('production.global_parts_inventory'))
        
    wb = Workbook()
    ws = wb.active
    ws.title = "Spis części"
    
    # Nagłówki
    headers = ['Projekt', 'Nazwa części', 'Element', 'Kategoria', 'Dostawca', 
               'Ilość wymagana', 'Ilość otrzymana', 'Cena jedn.', 'Wartość', 
               'Status', 'Data utworzenia', 'Uwagi']
    
    # Stylizacja nagłówków
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center")
    
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
    
    # Dane
    for row, part in enumerate(parts, 2):
        ws.cell(row=row, column=1, value=part.project.name)
        ws.cell(row=row, column=2, value=part.part_name)
        ws.cell(row=row, column=3, value=part.get_element_display())
        ws.cell(row=row, column=4, value=part.category or 'Bez kategorii')
        ws.cell(row=row, column=5, value=part.supplier_name or '-')
        ws.cell(row=row, column=6, value=part.required_quantity)
        ws.cell(row=row, column=7, value=part.received_quantity)
        ws.cell(row=row, column=8, value=part.unit_price or 0)
        ws.cell(row=row, column=9, value=part.get_total_cost())
        ws.cell(row=row, column=10, value=part.get_status_display())
        ws.cell(row=row, column=11, value=part.created_at.strftime('%Y-%m-%d') if part.created_at else '-')
        ws.cell(row=row, column=12, value=part.notes or '')
    
    # Podsumowanie
    total_row = len(parts) + 3
    ws.cell(row=total_row, column=1, value="PODSUMOWANIE").font = Font(bold=True)
    ws.cell(row=total_row, column=6, value=sum(p.required_quantity for p in parts)).font = Font(bold=True)
    ws.cell(row=total_row, column=7, value=sum(p.received_quantity for p in parts)).font = Font(bold=True)
    ws.cell(row=total_row, column=9, value=sum(p.get_total_cost() for p in parts if p.unit_price)).font = Font(bold=True)
    
    # Dostosuj szerokość kolumn
    for column in ws.columns:
        max_length = 0
        column_letter = column[0].column_letter
        for cell in column:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = min(max_length + 2, 50)
        ws.column_dimensions[column_letter].width = adjusted_width
    
    # Zapisz do pamięci
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    
    return send_file(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=f'spis_czesci_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
    )


def export_to_csv(parts):
    """Eksport do pliku CSV"""
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Nagłówki
    writer.writerow(['Projekt', 'Nazwa części', 'Element', 'Kategoria', 'Dostawca', 
                     'Ilość wymagana', 'Ilość otrzymana', 'Cena jedn.', 'Wartość', 
                     'Status', 'Data utworzenia', 'Uwagi'])
    
    # Dane
    for part in parts:
        writer.writerow([
            part.project.name,
            part.part_name,
            part.get_element_display(),
            part.category or 'Bez kategorii',
            part.supplier_name or '-',
            part.required_quantity,
            part.received_quantity,
            part.unit_price or 0,
            part.get_total_cost(),
            part.get_status_display(),
            part.created_at.strftime('%Y-%m-%d') if part.created_at else '-',
            part.notes or ''
        ])
    
    # Konwertuj na bytes z kodowaniem UTF-8 BOM dla Excel
    output_bytes = io.BytesIO()
    output_bytes.write('\ufeff'.encode('utf-8'))  # BOM dla UTF-8
    output_bytes.write(output.getvalue().encode('utf-8'))
    output_bytes.seek(0)
    
    return send_file(
        output_bytes,
        mimetype='text/csv',
        as_attachment=True,
        download_name=f'spis_czesci_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
    )


def export_to_pdf_inventory(parts):
    """Eksport spisu części do PDF"""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=1*cm,
        leftMargin=1*cm,
        topMargin=2*cm,
        bottomMargin=2*cm
    )
    
    elements = []
    styles = getSampleStyleSheet()
    
    # Tytuł
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Title'],
        fontSize=18,
        textColor=colors.HexColor('#1a237e'),
        spaceAfter=20,
        alignment=TA_CENTER
    )
    
    elements.append(Paragraph("SPIS CZĘŚCI RĘCZNYCH", title_style))
    elements.append(Spacer(1, 20))
    
    # Data generowania
    elements.append(Paragraph(f"Data generowania: {datetime.now().strftime('%d.%m.%Y %H:%M')}", styles['Normal']))
    elements.append(Spacer(1, 20))
    
    # Tabela części
    data = [['Projekt', 'Część', 'Element', 'Ilość', 'Wartość', 'Status']]
    
    total_value = 0
    for part in parts:
        data.append([
            part.project.name[:30],
            part.part_name[:40],
            part.get_element_display(),
            str(part.required_quantity),
            f'{part.get_total_cost():.2f} PLN' if part.unit_price else '-',
            part.get_status_display()
        ])
        if part.unit_price:
            total_value += part.get_total_cost()
    
    # Podsumowanie
    data.append(['', '', '', 'RAZEM:', f'{total_value:.2f} PLN', ''])
    
    # Utwórz tabelę
    table = Table(data, colWidths=[5*cm, 6*cm, 3*cm, 2*cm, 3*cm, 3*cm])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -2), colors.white),
        ('GRID', (0, 0), (-1, -2), 1, colors.grey),
        ('FONTNAME', (3, -1), (4, -1), 'Helvetica-Bold'),
        ('BACKGROUND', (3, -1), (4, -1), colors.HexColor('#e3f2fd')),
    ]))
    
    elements.append(table)
    
    # Generuj PDF
    doc.build(elements)
    buffer.seek(0)
    
    response = make_response(buffer.read())
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = f'attachment; filename=spis_czesci_{datetime.now().strftime("%Y%m%d_%H%M%S")}.pdf'
    
    return response


@production_bp.route('/order-parts-new/<int:project_id>')
@login_required
def order_parts_new(project_id):
    """Nowa strona zamawiania części"""
    project = Project.query.get_or_404(project_id)
    
    # Manager nie ma dostępu
    if current_user.role.name == 'Manager':
        flash('Nie masz dostępu do zamawiania części.', 'danger')
        return redirect(url_for('project.list'))
    
    return render_template('production/order_parts_new.html',
                          title='Zamów części',
                          project=project)


@production_bp.route('/create-parts-order/<int:project_id>', methods=['POST'])
@login_required
def create_parts_order(project_id):
    """Utwórz zamówienie części i wyślij do zatwierdzenia"""
    project = Project.query.get_or_404(project_id)
    
    if current_user.role.name == 'Manager':
        flash('Nie masz dostępu do zamawiania części.', 'danger')
        return redirect(url_for('project.list'))
    
    selected_parts = request.form.getlist('selected_parts[]')
    order_notes = request.form.get('order_notes', '')
    
    if not selected_parts:
        flash('Nie wybrano żadnych części do zamówienia.', 'warning')
        return redirect(url_for('production.order_parts_new', project_id=project_id))
    
    # Grupuj części po dostawcach
    orders_by_supplier = {}
    
    for part_str in selected_parts:
        part_type, part_id = part_str.split('_', 1)
        quantity_key = f'quantity_{part_str}'
        quantity = int(request.form.get(quantity_key, 0))
        
        if quantity > 0:
            # Pobierz część i dostawcę
            if part_type == 'manual':
                part = ProjectManualPart.query.get(int(part_id))
                if part:
                    supplier_name = part.supplier_name or 'Bez dostawcy'
                    part_name = part.part_name
                    unit_price = part.unit_price
            else:
                project_part = ProjectPart.query.get(int(part_id))
                if project_part:
                    part = project_part.part
                    supplier_name = (project_part.supplier.name if project_part.supplier 
                                   else part.supplier.name if part.supplier 
                                   else 'Bez dostawcy')
                    part_name = part.name
                    unit_price = part.price if hasattr(part, 'price') else None
            
            # Grupuj po dostawcy
            if supplier_name not in orders_by_supplier:
                orders_by_supplier[supplier_name] = []
            
            orders_by_supplier[supplier_name].append({
                'part_type': part_type,
                'part_id': int(part_id),
                'part_name': part_name,
                'quantity': quantity,
                'unit_price': unit_price
            })
    
    # Utwórz osobne zamówienie dla każdego dostawcy
    created_orders = []
    
    for supplier_name, items in orders_by_supplier.items():
        # Utwórz zamówienie
        order = PartsOrder(
            project_id=project_id,
            supplier_name=supplier_name,
            created_by=current_user.id,
            status='pending',
            notes=order_notes,
            created_at=datetime.utcnow()
        )
        db.session.add(order)
        db.session.flush()
        
        # Dodaj części do zamówienia
        total_value = 0
        for item_data in items:
            total_price = None
            if item_data['unit_price']:
                total_price = item_data['unit_price'] * item_data['quantity']
                total_value += total_price
            
            order_item = PartsOrderItem(
                order_id=order.id,
                part_type=item_data['part_type'],
                part_id=item_data['part_id'],
                part_name=item_data['part_name'],
                quantity_ordered=item_data['quantity'],
                unit_price=item_data['unit_price'],
                total_price=total_price
            )
            db.session.add(order_item)
        
        # Zaktualizuj wartość całkowitą zamówienia
        order.total_value = total_value
        created_orders.append(order)
    
    # Powiadom administratorów
    admin_users = User.query.join(Role).filter(Role.name == 'Administrator').all()
    for admin in admin_users:
        notification = Notification(
            user_id=admin.id,
            message=f'Nowe zamówienie części ({len(created_orders)} dostawców) w projekcie "{project.name}" wymaga zatwierdzenia.'
        )
        db.session.add(notification)
    
    db.session.commit()
    
    flash(f'Utworzono {len(created_orders)} zamówień dla różnych dostawców. Oczekują na zatwierdzenie.', 'success')
    
    # Przekieruj do strony potwierdzenia
    return render_template('production/order_created.html', 
                          project=project,
                          orders=created_orders)