# app/models/project_configuration.py
from datetime import datetime
from .. import db

class ProjectConfiguration(db.Model):
    """Model przechowujący szczegółową konfigurację fotela w projekcie"""
    __tablename__ = 'project_configurations'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), unique=True)
    
    # Główne elementy
    has_headrest = db.Column(db.Boolean, default=False)
    
    # Siedzisko
    seat_type = db.Column(db.String(20))  # stale, ruchome
    seat_foam_type = db.Column(db.String(50))  # lana, formowana, tapicerska
    seat_frame = db.Column(db.Boolean, default=False)
    seat_cover = db.Column(db.String(20))  # brak, pp, sklejka
    seat_width = db.Column(db.Integer)
    seat_depth = db.Column(db.Integer)
    
    # Oparcie
    backrest_height = db.Column(db.Integer)
    backrest_type = db.Column(db.String(20))  # stale, uchylne
    backrest_foam_type = db.Column(db.String(50))
    backrest_frame = db.Column(db.Boolean, default=False)
    backrest_cover = db.Column(db.String(20))
    
    # Tapicerka
    fabric_type = db.Column(db.String(100))
    stitching_pattern = db.Column(db.Text)
    
    # Podłokietniki
    armrest_type = db.Column(db.String(50))  # brak, city, jan_pu, drewniany, metalowy
    armrest_insert = db.Column(db.Boolean, default=False)
    
    # Elementy dodatkowe
    side_panels = db.Column(db.String(20))  # brak, skrajne, wszystkie
    cup_holders = db.Column(db.String(20))  # brak, city, standardowe
    has_table = db.Column(db.Boolean, default=False)
    has_writing_pad = db.Column(db.Boolean, default=False)
    
    # Kolory
    metal_color = db.Column(db.String(50))
    wood_color = db.Column(db.String(50))
    
    # Wymiary całkowite
    total_height = db.Column(db.Integer)
    
    # Numeracja
    has_seat_numbers = db.Column(db.Boolean, default=False)
    seat_number_type = db.Column(db.String(20))  # arabska, rzymska
    seat_number_location = db.Column(db.String(50))
    has_row_numbers = db.Column(db.Boolean, default=False)
    row_number_type = db.Column(db.String(20))
    row_number_location = db.Column(db.String(50))
    numeration_method = db.Column(db.String(50))  # haft, blaszka, nadruk, grawerowanie
    numeration_color = db.Column(db.String(50))
    
    # Spowalniacz
    has_retarder = db.Column(db.Boolean, default=False)
    retarder_type = db.Column(db.String(50))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relacja z projektem
    project = db.relationship('Project', backref=db.backref('configuration', uselist=False))
    
    def get_configuration_summary(self):
        """Zwraca podsumowanie konfiguracji w czytelnej formie"""
        summary = []
        
        # Model z/bez zagłówka
        model_desc = f"{self.project.chair_model.name}"
        if self.has_headrest is not None:
            model_desc += " z zagłówkiem" if self.has_headrest else " bez zagłówka"
        summary.append(f"Model: {model_desc}")
        
        # Siedzisko
        if self.seat_type:
            seat_desc = f"Siedzisko {self.seat_type}"
            if self.seat_foam_type:
                seat_desc += f", pianka {self.seat_foam_type}"
            if self.seat_frame:
                seat_desc += ", z ramką"
            if self.seat_cover and self.seat_cover != 'brak':
                seat_desc += f", osłona {self.seat_cover}"
            summary.append(seat_desc)
        
        # Oparcie
        if self.backrest_type:
            backrest_desc = f"Oparcie {self.backrest_type}"
            if self.backrest_height:
                backrest_desc += f" {self.backrest_height}cm"
            if self.backrest_foam_type:
                backrest_desc += f", pianka {self.backrest_foam_type}"
            summary.append(backrest_desc)
        
        # Tkanina
        if self.fabric_type:
            summary.append(f"Tkanina: {self.fabric_type}")
        
        # Podłokietniki
        if self.armrest_type and self.armrest_type != 'brak':
            summary.append(f"Podłokietniki: {self.armrest_type}")
        
        # Dodatki
        extras = []
        if self.side_panels and self.side_panels != 'brak':
            extras.append(f"boczki {self.side_panels}")
        if self.cup_holders and self.cup_holders != 'brak':
            extras.append(f"kubki {self.cup_holders}")
        if self.has_table:
            extras.append("stoliki")
        if self.has_writing_pad:
            extras.append("pulpity")
        
        if extras:
            summary.append(f"Dodatki: {', '.join(extras)}")
        
        # Numeracja
        if self.has_seat_numbers or self.has_row_numbers:
            num_desc = "Numeracja: "
            num_parts = []
            if self.has_seat_numbers:
                num_parts.append(f"miejsca ({self.seat_number_type})")
            if self.has_row_numbers:
                num_parts.append(f"rzędy ({self.row_number_type})")
            num_desc += ", ".join(num_parts)
            if self.numeration_method:
                num_desc += f" - {self.numeration_method}"
            summary.append(num_desc)
        
        return summary
    
    def __repr__(self):
        return f'<ProjectConfiguration for Project {self.project_id}>'


# Rozszerzenie modelu Project o nowe pola
def extend_project_model():
    """Dodaje nowe pola do modelu Project"""
    from .project import Project
    
    # Dodatkowe pola dla handlowców
    Project.client_name = db.Column(db.String(200))
    Project.quantity_1person = db.Column(db.Integer, default=0)
    Project.quantity_2person = db.Column(db.Integer, default=0)
    Project.quantity_straponteny = db.Column(db.Integer, default=0)
    Project.hall_slope_percentage = db.Column(db.Integer, default=0)
    Project.mounting_to_floor = db.Column(db.Boolean, default=True)
    Project.technical_drawing_path = db.Column(db.String(255))
    Project.additional_notes = db.Column(db.Text)
    
    # Metoda do pobierania podsumowania ilości
    def get_quantity_summary(self):
        summary = []
        if self.quantity_1person:
            summary.append(f"{self.quantity_1person} × 1-os.")
        if self.quantity_2person:
            summary.append(f"{self.quantity_2person} × 2-os.")
        if self.quantity_straponteny:
            summary.append(f"{self.quantity_straponteny} × straponteny")
        return ", ".join(summary) if summary else f"{self.quantity} szt."
    
    Project.get_quantity_summary = get_quantity_summary