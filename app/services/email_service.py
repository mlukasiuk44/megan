from flask import render_template, current_app
from flask_mail import Message
from datetime import datetime

from .. import mail, db
from ..models import EmailTemplate, EmailLog

def send_parts_order_email(parts_to_order, supplier, user_id):
    """
    Wysyła e-mail do dostawcy z listą części do zamówienia.
    
    Args:
        parts_to_order: Lista obiektów ProjectPart do zamówienia
        supplier: Obiekt Supplier (dostawca)
        user_id: ID użytkownika wysyłającego e-mail
    
    Returns:
        Boolean wskazujący, czy e-mail został pomyślnie wysłany
    """
    try:
        # Pobierz lub utwórz szablon e-maila
        template = EmailTemplate.query.filter_by(name='parts_order').first()
        if not template:
            template = EmailTemplate(
                name='parts_order',
                subject='Zamówienie dla projektu produkcji krzeseł',
                body="""
                Szanowni Państwo {{ supplier.name }},
                
                Chcielibyśmy zamówić następujące części do naszego projektu produkcji krzeseł:
                
                {% for part in parts %}
                - {{ part.part.name }}: {{ part.required_quantity }} sztuk
                {% endfor %}
                
                Projekt: {{ project.name }}
                Termin: {{ project.deadline.strftime('%Y-%m-%d') }}
                
                Prosimy o potwierdzenie otrzymania tego zamówienia i podanie przewidywanego terminu dostawy.
                
                Z poważaniem,
                System Zarządzania Produkcją Krzeseł
                """
            )
            db.session.add(template)
            db.session.commit()
        
        # Pobierz projekt z pierwszej części
        project = parts_to_order[0].project
        
        # Przygotuj treść wiadomości
        subject = template.subject
        body = render_template_string(
            template.body,
            supplier=supplier,
            parts=parts_to_order,
            project=project
        )
        
        # Utwórz wiadomość e-mail
        msg = Message(
            subject=subject,
            recipients=[supplier.email],
            body=body,
            sender=current_app.config['MAIL_DEFAULT_SENDER']
        )
        
        # Wyślij e-mail
        mail.send(msg)
        
        # Zapisz log e-maila
        email_log = EmailLog(
            template_id=template.id,
            recipient=supplier.email,
            subject=subject,
            body=body,
            sent_by=user_id
        )
        db.session.add(email_log)
        db.session.commit()
        
        return True
    
    except Exception as e:
        current_app.logger.error(f"Błąd podczas wysyłania e-maila: {str(e)}")
        return False


def render_template_string(template_string, **context):
    """
    Prosty mechanizm renderowania szablonów e-mail.
    Obsługuje podstawową składnię podobną do Jinja2.
    
    Args:
        template_string: Ciąg szablonu
        context: Zmienne szablonu
    
    Returns:
        Wyrenderowany szablon
    """
    # Zamień zmienne
    for key, value in context.items():
        template_string = template_string.replace("{{ " + key + " }}", str(value))
    
    # Przetwarzaj pętle for
    import re
    for_pattern = r"{% for (\w+) in (\w+) %}(.*?){% endfor %}"
    
    def replace_for_loop(match):
        var_name = match.group(1)
        collection_name = match.group(2)
        loop_content = match.group(3)
        
        collection = context.get(collection_name, [])
        if not collection:
            return ""
        
        result = []
        for item in collection:
            item_content = loop_content
            for attr_name in dir(item):
                if not attr_name.startswith("_"):
                    attr_value = getattr(item, attr_name)
                    if callable(attr_value):
                        continue
                    item_content = item_content.replace("{{ " + var_name + "." + attr_name + " }}", str(attr_value))
            result.append(item_content)
        
        return "".join(result)
    
    while re.search(for_pattern, template_string, re.DOTALL):
        template_string = re.sub(for_pattern, replace_for_loop, template_string, flags=re.DOTALL)
    
    return template_string