# C:\chair_production_system\app\forms\project.py
from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed, FileRequired
from wtforms import StringField, SelectField, IntegerField, BooleanField, DateField, TextAreaField, SubmitField, DecimalField
from wtforms.validators import DataRequired, Optional, NumberRange, Length
from datetime import date
from wtforms import StringField, SelectField, IntegerField, BooleanField, TextAreaField, SubmitField
from wtforms.validators import Optional, NumberRange

class ProjectConfigurationForm(FlaskForm):
    """Formularz konfiguracji projektu"""
    
    # Zagłówek
    has_headrest = BooleanField('Czy z zagłówkiem', validators=[Optional()])
    
    # Siedzisko
    seat_type = SelectField('Typ siedziska', choices=[
        ('', 'Brak'),
        ('stałe', 'Stałe'),
        ('ruchome', 'Ruchome')
    ], validators=[Optional()])
    
    seat_foam_type = StringField('Typ pianki siedziska', validators=[Optional()])
    seat_frame = BooleanField('Rama/wkład siedziska', validators=[Optional()])
    seat_cover = SelectField('Osłona siedziska', choices=[
        ('', 'Brak'),
        ('PP', 'PP'),
        ('sklejka', 'Sklejka'),
        ('inne', 'Inne')
    ], validators=[Optional()])
    
    seat_width = IntegerField('Szerokość siedziska (cm)', validators=[
        Optional(),
        NumberRange(min=30, max=100)
    ])
    
    seat_depth = IntegerField('Głębokość siedziska (cm)', validators=[
        Optional(),
        NumberRange(min=30, max=100)
    ])
    
    # Oparcie
    backrest_height = IntegerField('Wysokość oparcia (cm)', validators=[
        Optional(),
        NumberRange(min=50, max=150)
    ])
    
    backrest_type = SelectField('Typ oparcia', choices=[
        ('', 'Brak'),
        ('stałe', 'Stałe'),
        ('ruchome', 'Ruchome')
    ], validators=[Optional()])
    
    backrest_foam_type = StringField('Typ pianki oparcia', validators=[Optional()])
    backrest_frame = BooleanField('Rama/wkład oparcia', validators=[Optional()])
    backrest_cover = SelectField('Osłona oparcia', choices=[
        ('', 'Brak'),
        ('PP', 'PP'),
        ('sklejka', 'Sklejka'),
        ('inne', 'Inne')
    ], validators=[Optional()])
    
    # Tkanina
    fabric_type = StringField('Rodzaj tkaniny', validators=[Optional()])
    stitching_pattern = TextAreaField('Wzór przeszycia', validators=[Optional()])
    
    # Podłokietniki
    armrest_type = StringField('Typ podłokietnika', validators=[Optional()])
    armrest_insert = BooleanField('Wkład podłokietnika', validators=[Optional()])
    
    # Akcesoria
    side_panels = SelectField('Boczki', choices=[
        ('', 'Brak'),
        ('skrajne', 'Skrajne'),
        ('wszystkie', 'Wszystkie')
    ], validators=[Optional()])
    
    cup_holders = SelectField('Uchwyty na kubki', choices=[
        ('', 'Brak'),
        ('City', 'City'),
        ('standardowe', 'Standardowe')
    ], validators=[Optional()])
    
    has_table = BooleanField('Stoliki', validators=[Optional()])
    has_writing_pad = BooleanField('Pulpity', validators=[Optional()])
    
    # Kolory
    metal_color = StringField('Kolor elementów metalowych', validators=[Optional()])
    wood_color = StringField('Kolor elementów drewnianych', validators=[Optional()])
    
    # Wysokość
    total_height = IntegerField('Wysokość całkowita (cm)', validators=[
        Optional(),
        NumberRange(min=80, max=150)
    ])
    
    # Numeracja miejsc
    has_seat_numbers = BooleanField('Numeracja miejsc', validators=[Optional()])
    seat_number_type = SelectField('Typ numeracji miejsc', choices=[
        ('', 'Brak'),
        ('arabska', 'Arabska'),
        ('rzymska', 'Rzymska')
    ], validators=[Optional()])
    seat_number_location = StringField('Lokalizacja numeracji miejsc', validators=[Optional()])
    
    # Numeracja rzędów
    has_row_numbers = BooleanField('Numeracja rzędów', validators=[Optional()])
    row_number_type = SelectField('Typ numeracji rzędów', choices=[
        ('', 'Brak'),
        ('arabska', 'Arabska'),
        ('rzymska', 'Rzymska')
    ], validators=[Optional()])
    row_number_location = StringField('Lokalizacja numeracji rzędów', validators=[Optional()])
    
    # Metoda numeracji
    numeration_method = SelectField('Metoda numeracji', choices=[
        ('', 'Brak'),
        ('haft komputerowy', 'Haft komputerowy'),
        ('blaszka', 'Blaszka aluminiowa'),
        ('naklejka', 'Naklejka')
    ], validators=[Optional()])
    numeration_color = StringField('Kolor numeracji', validators=[Optional()])
    
    # Spowalniacz
    has_retarder = BooleanField('Spowalniacz', validators=[Optional()])
    retarder_type = StringField('Typ spowalniacza', validators=[Optional()])
    
    submit = SubmitField('Zapisz konfigurację')

class ProjectForm(FlaskForm):
    """Kompletny formularz do tworzenia projektów z pełną konfiguracją"""
    
    # ===== PODSTAWOWE INFORMACJE =====
    name = StringField('Nazwa projektu', validators=[
        DataRequired(),
        Length(min=3, max=100, message='Nazwa projektu musi zawierać od 3 do 100 znaków')
    ])
    
    client_name = StringField('Nazwa klienta/instytucji', validators=[
        DataRequired(),
        Length(max=200)
    ])
    
    # ===== ILOŚCI =====
    quantity = IntegerField('Całkowita ilość miejsc', validators=[
        DataRequired(),
        NumberRange(min=1, message='Ilość musi wynosić co najmniej 1')
    ])
    
    quantity_1person = IntegerField('Fotele 1-osobowe', validators=[
        Optional(),
        NumberRange(min=0)
    ], default=0)
    
    quantity_2person = IntegerField('Fotele 2-osobowe', validators=[
        Optional(),
        NumberRange(min=0)
    ], default=0)
    
    quantity_straponteny = IntegerField('Straponteny', validators=[
        Optional(),
        NumberRange(min=0)
    ], default=0)
    
    # ===== TERMIN I PRIORYTET =====
    deadline = DateField('Termin realizacji', validators=[
        DataRequired(message='Proszę określić termin')
    ], format='%Y-%m-%d')
    
    priority = SelectField('Priorytet', 
                          choices=[
                              ('normal', 'Normalny'), 
                              ('urgent', 'Pilny'), 
                              ('very_urgent', 'Bardzo Pilny')
                          ],
                          default='normal',
                          validators=[DataRequired()])
    
    # ===== MONTAŻ =====
    assembly_required = BooleanField('Wymaga montażu')
    mounting_to_floor = BooleanField('Montaż do podłogi', default=True)
    hall_slope_percentage = IntegerField('Pochył widowni (%)', validators=[
        Optional(),
        NumberRange(min=0, max=100)
    ], default=0)
    
    # ===== SZCZEGÓŁOWA KONFIGURACJA KRZESŁA =====
    
    # Zagłówek
    has_headrest = BooleanField('Czy z zagłówkiem')
    
    # Siedzisko
    seat_type = SelectField('Typ siedziska', choices=[
        ('', '-- Wybierz --'),
        ('stałe', 'Stałe'),
        ('ruchome', 'Ruchome')
    ], validators=[Optional()])
    
    seat_foam_type = StringField('Typ pianki siedziska', validators=[
        Optional(),
        Length(max=50)
    ], render_kw={'placeholder': 'np. lana'})
    
    seat_frame = BooleanField('Rama/wkład siedziska')
    
    seat_cover = SelectField('Osłona siedziska', choices=[
        ('', 'Brak'),
        ('PP', 'PP'),
        ('sklejka', 'Sklejka'),
        ('inne', 'Inne')
    ], validators=[Optional()])
    
    seat_width = IntegerField('Szerokość siedziska (cm)', validators=[
        Optional(),
        NumberRange(min=30, max=100)
    ])
    
    seat_depth = IntegerField('Głębokość siedziska (cm)', validators=[
        Optional(),
        NumberRange(min=30, max=100)
    ])
    
    # Oparcie
    backrest_height = IntegerField('Wysokość oparcia (cm)', validators=[
        Optional(),
        NumberRange(min=50, max=150)
    ])
    
    backrest_type = SelectField('Typ oparcia', choices=[
        ('', '-- Wybierz --'),
        ('stałe', 'Stałe'),
        ('ruchome', 'Ruchome')
    ], validators=[Optional()])
    
    backrest_foam_type = StringField('Typ pianki oparcia', validators=[
        Optional(),
        Length(max=50)
    ], render_kw={'placeholder': 'np. lana'})
    
    backrest_frame = BooleanField('Rama/wkład oparcia')
    
    backrest_cover = SelectField('Osłona oparcia', choices=[
        ('', 'Brak'),
        ('PP', 'PP'),
        ('sklejka', 'Sklejka'),
        ('inne', 'Inne')
    ], validators=[Optional()])
    
    # Tkanina i przeszycia
    fabric_type = StringField('Rodzaj tkaniny', validators=[
        Optional(),
        Length(max=100)
    ], render_kw={'placeholder': 'np. Aquaclean Mystic 11, Suedina nr'})
    
    stitching_pattern = TextAreaField('Wzór przeszycia', validators=[
        Optional(),
        Length(max=500)
    ], render_kw={'placeholder': 'np. jak na zdjęciu JT', 'rows': 3})
    
    # Podłokietniki
    armrest_type = StringField('Typ podłokietnika', validators=[
        Optional(),
        Length(max=50)
    ], render_kw={'placeholder': 'np. Jan PU, City'})
    
    armrest_insert = BooleanField('Wkład podłokietnika')
    
    # Akcesoria
    side_panels = SelectField('Boczki', choices=[
        ('', 'Brak'),
        ('skrajne', 'Skrajne'),
        ('wszystkie', 'Wszystkie')
    ], validators=[Optional()])
    
    cup_holders = SelectField('Uchwyty na kubki', choices=[
        ('', 'Brak'),
        ('City', 'City'),
        ('standardowe', 'Standardowe')
    ], validators=[Optional()])
    
    has_table = BooleanField('Stoliki')
    has_writing_pad = BooleanField('Pulpity')
    
    # Kolory
    metal_color = StringField('Kolor elementów metalowych', validators=[
        Optional(),
        Length(max=50)
    ], render_kw={'placeholder': 'np. czarny'})
    
    wood_color = StringField('Kolor elementów drewnianych', validators=[
        Optional(),
        Length(max=50)
    ], render_kw={'placeholder': 'np. buk, nie dotyczy'})
    
    # Wysokość całkowita
    total_height = IntegerField('Wysokość całkowita (cm)', validators=[
        Optional(),
        NumberRange(min=80, max=150)
    ])
    
    # ===== NUMERACJA =====
    
    # Numeracja miejsc
    has_seat_numbers = BooleanField('Numeracja miejsc')
    
    seat_number_type = SelectField('Typ numeracji miejsc', choices=[
        ('', 'Brak'),
        ('arabska', 'Arabska'),
        ('rzymska', 'Rzymska')
    ], validators=[Optional()])
    
    seat_number_location = StringField('Lokalizacja numeracji miejsc', validators=[
        Optional(),
        Length(max=50)
    ], render_kw={'placeholder': 'np. na górnej części oparcia, na środku'})
    
    # Numeracja rzędów
    has_row_numbers = BooleanField('Numeracja rzędów')
    
    row_number_type = SelectField('Typ numeracji rzędów', choices=[
        ('', 'Brak'),
        ('arabska', 'Arabska'),
        ('rzymska', 'Rzymska')
    ], validators=[Optional()])
    
    row_number_location = StringField('Lokalizacja numeracji rzędów', validators=[
        Optional(),
        Length(max=50)
    ], render_kw={'placeholder': 'np. na skrajnych bokach'})
    
    numeration_method = SelectField('Metoda numeracji', choices=[
        ('', 'Brak'),
        ('haft komputerowy', 'Haft komputerowy'),
        ('blaszka', 'Blaszka aluminiowa'),
        ('naklejka', 'Naklejka')
    ], validators=[Optional()])
    
    numeration_color = StringField('Kolor numeracji', validators=[
        Optional(),
        Length(max=50)
    ], render_kw={'placeholder': 'np. srebrny'})
    
    # ===== SPOWALNIACZ =====
    has_retarder = BooleanField('Spowalniacz')
    
    retarder_type = StringField('Typ spowalniacza', validators=[
        Optional(),
        Length(max=50)
    ])
    
    # ===== SPECYFIKACJA CZĘŚCI - NOWE POLE =====
    manual_parts_specification = TextAreaField('Specyfikacja części do produkcji', validators=[
        Optional(),
        Length(max=5000)
    ], render_kw={
        'rows': 10, 
        'placeholder': '''Wpisz dokładną specyfikację części potrzebnych do produkcji.
Przykład:
- Rama siedziska stalowa - 100 szt.
- Pianka siedziska T25 - 100 szt.
- Mechanizm składania typ A - 100 szt.
- Śruby M8x40 - 400 szt.
- Podkładki stalowe fi8 - 800 szt.
itp.'''
    })
    
    # ===== DODATKOWE INFORMACJE =====
    additional_notes = TextAreaField('Dodatkowe uwagi', validators=[
        Optional(),
        Length(max=1000)
    ], render_kw={'rows': 4})
    
    # ===== PLIKI =====
    hall_plan = FileField('Rzut sali (PDF)', validators=[
        Optional(),
        FileAllowed(['pdf'], 'Tylko pliki PDF!')
    ])
    
    technical_drawing_path = FileField('Rysunek techniczny (PDF)', validators=[
        Optional(),
        FileAllowed(['pdf'], 'Tylko pliki PDF!')
    ])
    
    submit = SubmitField('Utwórz projekt')
    
    def validate_deadline(self, field):
        if field.data < date.today():
            field.errors.append('Termin nie może być w przeszłości')
            return False
        return True
    
    def validate_quantity(self, field):
        """Sprawdź czy suma ilości zgadza się z całkowitą ilością"""
        if self.quantity_1person.data or self.quantity_2person.data or self.quantity_straponteny.data:
            sum_parts = (self.quantity_1person.data or 0) + (self.quantity_2person.data or 0) + (self.quantity_straponteny.data or 0)
            if sum_parts != field.data:
                field.errors.append(f'Suma ilości części ({sum_parts}) nie zgadza się z całkowitą ilością ({field.data})')
                return False
        return True


class TicketForm(FlaskForm):
    """Formularz do tworzenia i zarządzania zgłoszeniami/zadaniami"""
    title = StringField('Tytuł', validators=[
        DataRequired(),
        Length(min=3, max=100, message='Tytuł musi zawierać od 3 do 100 znaków')
    ])
    
    description = TextAreaField('Opis', validators=[
        Optional(),
        Length(max=500, message='Opis nie może przekraczać 500 znaków')
    ])
    
    assigned_to = SelectField('Przypisz do', coerce=int, validators=[
        Optional()
    ])
    
    status = SelectField('Status', choices=[
        ('open', 'Otwarte'),
        ('in_progress', 'W trakcie'),
        ('closed', 'Zamknięte')
    ], validators=[Optional()])
    
    submit = SubmitField('Zapisz zgłoszenie')


class ProjectFilterForm(FlaskForm):
    """Formularz do filtrowania projektów"""
    status = SelectField('Status', choices=[
        ('', 'Wszystkie'),
        ('submitted', 'Złożone'),
        ('approved', 'Zatwierdzone'),
        ('in_progress', 'W trakcie'),
        ('completed', 'Ukończone'),
        ('rejected', 'Odrzucone')
    ], validators=[Optional()])
    
    model_id = SelectField('Model krzesła', coerce=int, validators=[Optional()])
    
    priority = SelectField('Priorytet', choices=[
        ('', 'Wszystkie'),
        ('normal', 'Normalny'),
        ('urgent', 'Pilny'),
        ('very_urgent', 'Bardzo Pilny')
    ], validators=[Optional()])
    
    date_from = DateField('Od daty', validators=[Optional()], format='%Y-%m-%d')
    date_to = DateField('Do daty', validators=[Optional()], format='%Y-%m-%d')
    
    submit = SubmitField('Filtruj')