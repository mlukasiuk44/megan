# C:\chair_production_system\app\forms\admin.py
from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from ..models import supplier
from wtforms import StringField, PasswordField, SelectField, TextAreaField, IntegerField, BooleanField, SubmitField, DecimalField, FieldList, FormField, HiddenField
from wtforms.validators import DataRequired, Email, EqualTo, Length, Optional, NumberRange

class UserForm(FlaskForm):
    username = StringField('Nazwa użytkownika', validators=[DataRequired()])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Hasło', validators=[
        Optional(),
        Length(min=8, message='Hasło musi mieć co najmniej 8 znaków')
    ])
    password2 = PasswordField('Potwierdź hasło', validators=[
        EqualTo('password', message='Hasła muszą być identyczne')
    ])
    role = SelectField('Rola', coerce=int, validators=[DataRequired()])
    submit = SubmitField('Zapisz użytkownika')


class PartCategoryForm(FlaskForm):
    name = StringField('Nazwa kategorii', validators=[DataRequired()])
    submit = SubmitField('Zapisz kategorię')


class SupplierForm(FlaskForm):
    name = StringField('Nazwa', validators=[DataRequired()])
    email = StringField('Email', validators=[Email(), Optional()])
    phone = StringField('Telefon', validators=[Optional()])
    contact_person = StringField('Osoba kontaktowa', validators=[Optional()])
    notes = TextAreaField('Uwagi/Komentarze', validators=[Optional()], 
                         render_kw={'rows': 4, 'placeholder': 'Dodatkowe informacje o dostawcy, warunki współpracy, uwagi...'})
    submit = SubmitField('Zapisz')


class PartForm(FlaskForm):
    name = StringField('Nazwa części', validators=[DataRequired()])
    category_id = SelectField('Kategoria', coerce=int, validators=[DataRequired()])
    supplier_id = SelectField('Dostawca', coerce=int, validators=[Optional()])
    description = TextAreaField('Opis')
    #stock_quantity = IntegerField('Ilość na magazynie', validators=[Optional()], default=0)
    submit = SubmitField('Zapisz')
    
    def __init__(self, *args, **kwargs):
        super(PartForm, self).__init__(*args, **kwargs)
        # Import Supplier wewnątrz __init__ aby uniknąć circular imports
        from ..models import Supplier
        # Dodaj pustą opcję dla dostawcy
        self.supplier_id.choices = [(0, '-- Bez dostawcy --')] + [(s.id, s.name) for s in Supplier.query.all()]


class ChairModelForm(FlaskForm):
    name = StringField('Nazwa modelu', validators=[DataRequired()])
    description = TextAreaField('Opis', validators=[Optional()])
    image = FileField('Zdjęcie modelu', validators=[
        Optional(),
        FileAllowed(['jpg', 'png', 'jpeg'], 'Tylko obrazy!')
    ])
    submit = SubmitField('Zapisz model')


class ModelPartForm(FlaskForm):
    part_id = SelectField('Część', coerce=int, validators=[DataRequired()])
    quantity_per_chair = IntegerField('Ilość na krzesło', default=1, validators=[NumberRange(min=1)])
    is_backrest = BooleanField('Czy jest oparciem')
    is_seat = BooleanField('Czy jest siedziskiem')
    is_leg = BooleanField('Czy jest nogą')
    submit = SubmitField('Dodaj część do modelu')
    

class PartCostForm(FlaskForm):
    """Form for individual part cost in a project"""
    part_id = HiddenField('Part ID')
    part_name = StringField('Part Name', render_kw={'readonly': True})
    required_quantity = IntegerField('Required Quantity', render_kw={'readonly': True})
    cost = DecimalField('Total Cost', 
                       validators=[Optional(), NumberRange(min=0)],
                       places=2,
                       render_kw={'placeholder': '0.00'})
    
    # Remove csrf token for subforms
    class Meta:
        csrf = False


class ProjectCostForm(FlaskForm):
    """Form for managing all part costs in a project"""
    project_price = DecimalField('Cena projektu dla klienta', 
                                validators=[Optional(), NumberRange(min=0)],
                                places=2,
                                render_kw={'placeholder': '0.00'},
                                description='Całkowita kwota za którą firma wykonuje projekt')
    parts = FieldList(FormField(PartCostForm), min_entries=0)
    submit = SubmitField('Zapisz koszty')


class SinglePartCostForm(FlaskForm):
    """Form for updating cost of a single part"""
    cost = DecimalField('Koszt całkowity', 
                       validators=[Optional(), NumberRange(min=0, message='Koszt nie może być ujemny')],
                       places=2,
                       description='Wprowadź całkowity koszt dla wymaganej ilości części')
    submit = SubmitField('Zaktualizuj koszt')
    
    

class ProjectConfigurationForm(FlaskForm):
    """Form for project configuration"""
    # Wood options
    backrest_wood = SelectField('Drewno na oparcie', 
                               choices=[
                                   ('oak', 'Dąb'),
                                   ('beech', 'Buk'),
                                   ('pine', 'Sosna'),
                                   ('birch', 'Brzoza'),
                                   ('walnut', 'Orzech'),
                                   ('cherry', 'Wiśnia'),
                                   ('mahogany', 'Mahoń'),
                                   ('other', 'Inne')
                               ],
                               validators=[DataRequired()])
    
    seat_wood = SelectField('Drewno na siedzisko', 
                           choices=[
                               ('oak', 'Dąb'),
                               ('beech', 'Buk'),
                               ('pine', 'Sosna'),
                               ('birch', 'Brzoza'),
                               ('walnut', 'Orzech'),
                               ('cherry', 'Wiśnia'),
                               ('mahogany', 'Mahoń'),
                               ('other', 'Inne')
                           ],
                           validators=[DataRequired()])
    
    # Fabric options
    fabric_type = SelectField('Rodzaj tkaniny', 
                             choices=[
                                 ('none', 'Bez tkaniny'),
                                 ('cotton', 'Bawełna'),
                                 ('linen', 'Len'),
                                 ('velvet', 'Welur'),
                                 ('leather', 'Skóra'),
                                 ('synthetic', 'Tkanina syntetyczna'),
                                 ('wool', 'Wełna'),
                                 ('other', 'Inne')
                             ],
                             validators=[Optional()])
    
    fabric_color = StringField('Kolor tkaniny', validators=[Optional(), Length(max=100)])
    
    # Paint options
    paint_type = SelectField('Rodzaj malowania', 
                            choices=[
                                ('none', 'Bez malowania'),
                                ('lacquer', 'Lakier'),
                                ('stain', 'Bejca'),
                                ('oil', 'Olej'),
                                ('wax', 'Wosk'),
                                ('paint', 'Farba'),
                                ('other', 'Inne')
                            ],
                            validators=[Optional()])
    
    paint_color = StringField('Kolor malowania', validators=[Optional(), Length(max=100)])
    
    # Additional options
    special_requirements = TextAreaField('Wymagania specjalne', 
                                       validators=[Optional()],
                                       render_kw={'rows': 4})
    
    has_armrests = BooleanField('Podłokietniki')
    has_cushion = BooleanField('Poduszka')
    has_decorative_elements = BooleanField('Elementy dekoracyjne')
    
    # Dimensions
    width = DecimalField('Szerokość (cm)', places=2, validators=[Optional(), NumberRange(min=0)])
    depth = DecimalField('Głębokość (cm)', places=2, validators=[Optional(), NumberRange(min=0)])
    height = DecimalField('Wysokość (cm)', places=2, validators=[Optional(), NumberRange(min=0)])
    seat_height = DecimalField('Wysokość siedziska (cm)', places=2, validators=[Optional(), NumberRange(min=0)])
    
    notes = TextAreaField('Uwagi', validators=[Optional()], render_kw={'rows': 3})
    
    submit = SubmitField('Zapisz konfigurację')