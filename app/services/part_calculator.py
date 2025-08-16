from ..models import ModelPart, Part

def calculate_required_parts(chair_model, quantity, rows=None):
    """
    Oblicza wymagane części dla projektu na podstawie modelu krzesła i ilości.
    
    Args:
        chair_model: Model krzesła
        quantity: Liczba krzeseł
        rows: Liczba rzędów (jeśli dotyczy)
    
    Returns:
        Słownik z part_id jako klucz i wymaganą ilością jako wartość
    """
    required_parts = {}
    
    # Pobierz wszystkie części dla tego modelu
    model_parts = ModelPart.query.filter_by(model_id=chair_model.id).all()
    
    for model_part in model_parts:
        if model_part.is_backrest or model_part.is_seat:
            # Dla oparć i siedzisk ilość jest taka sama jak ilość krzeseł
            required_parts[model_part.part_id] = quantity * model_part.quantity_per_chair
        
        elif model_part.is_leg and rows is not None and rows > 0:
            # Dla nóg oblicz na podstawie rzędów
            # Wzór: nogi na rząd = krzesła na rząd + 1
            # Całkowita liczba nóg = nogi na rząd * liczba rzędów
            chairs_per_row = quantity / rows
            legs_per_row = chairs_per_row + 1
            required_parts[model_part.part_id] = int(legs_per_row * rows * model_part.quantity_per_chair)
        
        else:
            # Dla innych części po prostu pomnóż przez ilość
            required_parts[model_part.part_id] = quantity * model_part.quantity_per_chair
    
    return required_parts