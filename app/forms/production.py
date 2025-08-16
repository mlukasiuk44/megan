# C:\chair_production_system\app\forms\production.py
from flask_wtf import FlaskForm
from wtforms import StringField, IntegerField, TextAreaField, SubmitField, SelectField, DecimalField, BooleanField
from wtforms.validators import DataRequired, Optional, NumberRange, Length

# Define choices for element field
ELEMENT_CHOICES = [
    ('', '-- Wybierz element --'),
    ('oparcie', 'Oparcie'),
    ('siedzisko', 'Siedzisko'),
    ('noga', 'Noga'),
    ('dodatki', 'Dodatki'),
    ('inne', 'Inne')
]

CATEGORY_CHOICES = [
    ('', '-- Wybierz kategorię --'),
    ('Metal', 'Metal'),
    ('Drewno', 'Drewno'),
    ('Pianka', 'Pianka'),
    ('Tkanina', 'Tkanina'),
    ('Inne', 'Inne')
]

class ManualPartForm(FlaskForm):
    """Formularz do ręcznego dodawania części"""
    part_name = StringField('Nazwa części', validators=[
        DataRequired(),
        Length(min=3, max=200, message='Nazwa części musi zawierać od 3 do 200 znaków')
    ], render_kw={'placeholder': 'np. Rama siedziska stalowa'})
    
    element = SelectField('Element krzesła', 
                         choices=ELEMENT_CHOICES,
                         default='inne',
                         validators=[Optional()])
    
    category = SelectField('Kategoria', 
                          choices=CATEGORY_CHOICES,
                          validators=[Optional()],
                          render_kw={'placeholder': 'np. Metal, Drewno, Pianka'})
    
    supplier_name = StringField('Dostawca', validators=[
        Optional(),
        Length(max=200)
    ], render_kw={'placeholder': 'np. Firma XYZ Sp. z o.o.'})
    
    required_quantity = IntegerField('Wymagana ilość', validators=[
        DataRequired(),
        NumberRange(min=1, message='Ilość musi wynosić co najmniej 1')
    ])
    
    unit_price = DecimalField('Cena jednostkowa (PLN)', validators=[
        Optional(),
        NumberRange(min=0)
    ], places=2)
    
    notes = TextAreaField('Uwagi', validators=[
        Optional(),
        Length(max=500)
    ], render_kw={'rows': 3, 'placeholder': 'Dodatkowe uwagi dotyczące części'})
    
    submit = SubmitField('Dodaj część')


class EditManualPartForm(FlaskForm):
    """Formularz do edycji ręcznie dodanej części"""
    part_name = StringField('Nazwa części', validators=[
        DataRequired(),
        Length(min=3, max=200)
    ])
    
    element = SelectField('Element krzesła', 
                         choices=ELEMENT_CHOICES,
                         default='inne',
                         validators=[Optional()])
    
    category = SelectField('Kategoria', 
                          choices=CATEGORY_CHOICES,
                          validators=[Optional()])
    
    supplier_name = StringField('Dostawca', validators=[
        Optional(),
        Length(max=200)
    ])
    
    required_quantity = IntegerField('Wymagana ilość', validators=[
        DataRequired(),
        NumberRange(min=1)
    ])
    
    unit_price = DecimalField('Cena jednostkowa (PLN)', validators=[
        Optional(),
        NumberRange(min=0)
    ], places=2)
    
    notes = TextAreaField('Uwagi', validators=[
        Optional(),
        Length(max=500)
    ], render_kw={'rows': 3})
    
    submit = SubmitField('Zapisz zmiany')


class UpdateManualPartsForm(FlaskForm):
    """Formularz do aktualizacji otrzymanych ilości ręcznych części"""
    # Dynamiczne pola będą dodane podczas tworzenia formularza
    submit = SubmitField('Aktualizuj ilości')


class OrderManualPartsForm(FlaskForm):
    """Formularz do zamawiania ręcznych części"""
    supplier_name = StringField('Nazwa dostawcy', validators=[
        DataRequired(),
        Length(min=3, max=200)
    ], render_kw={'placeholder': 'Wpisz nazwę dostawcy'})
    
    selected_parts = SelectField('Części do zamówienia', 
                                validators=[DataRequired()],
                                choices=[],
                                render_kw={'multiple': True, 'size': 10})
    
    order_notes = TextAreaField('Uwagi do zamówienia', validators=[
        Optional(),
        Length(max=1000)
    ], render_kw={'rows': 4})
    
    submit = SubmitField('Oznacz jako zamówione')


class ImportPartsFromSpecificationForm(FlaskForm):
    """Formularz do importu części ze specyfikacji"""
    submit = SubmitField('Importuj części ze specyfikacji projektu')


# Stare formularze zachowane dla kompatybilności
class UpdatePartsForm(FlaskForm):
    """Formularz do aktualizacji części"""
    submit = SubmitField('Aktualizuj ilości')


class OrderPartsForm(FlaskForm):
    """Formularz do zamawiania części"""
    supplier_id = SelectField('Dostawca', coerce=int, validators=[DataRequired()])
    submit = SubmitField('Zamów części')


class AddPartForm(FlaskForm):
    """Formularz do dodawania części do projektu"""
    part_id = SelectField('Część', coerce=int, validators=[DataRequired()])
    supplier_id = SelectField('Dostawca', coerce=int, validators=[Optional()])
    required_quantity = IntegerField('Wymagana ilość', validators=[
        DataRequired(),
        NumberRange(min=1, message='Ilość musi wynosić co najmniej 1')
    ])
    notes = TextAreaField('Uwagi', validators=[Optional()], render_kw={'rows': 3})
    submit = SubmitField('Dodaj część')


class EditPartForm(FlaskForm):
    """Formularz do edycji części w projekcie"""
    supplier_id = SelectField('Dostawca', coerce=int, validators=[Optional()])
    required_quantity = IntegerField('Wymagana ilość', validators=[
        DataRequired(),
        NumberRange(min=1, message='Ilość musi wynosić co najmniej 1')
    ])
    notes = TextAreaField('Uwagi', validators=[Optional()], render_kw={'rows': 3})
    submit = SubmitField('Zapisz zmiany')


def create_part_update_form(project_parts):
    """Tworzy dynamiczny formularz do aktualizacji części"""
    class DynamicForm(UpdatePartsForm):
        pass
    
    for part in project_parts:
        field_name = f'part_{part.part_id}'
        field = IntegerField(
            part.part.name,
            validators=[NumberRange(min=0, max=part.required_quantity)],
            default=part.received_quantity
        )
        setattr(DynamicForm, field_name, field)
    
    return DynamicForm()


def create_manual_part_update_form(manual_parts):
    """Tworzy dynamiczny formularz do aktualizacji ręcznych części"""
    class DynamicForm(UpdateManualPartsForm):
        pass
    
    for part in manual_parts:
        field_name = f'manual_part_{part.id}'
        field = IntegerField(
            part.part_name,
            validators=[NumberRange(min=0, max=part.required_quantity)],
            default=part.received_quantity
        )
        setattr(DynamicForm, field_name, field)
    
    return DynamicForm()