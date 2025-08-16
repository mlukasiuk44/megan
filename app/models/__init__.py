# app/models/__init__.py
# Poprawna kolejność importów - Supplier PRZED Part

from .user import User, Role
from .supplier import Supplier  # Supplier musi być przed Part
from .part import Part, PartCategory
from .chair_model import ChairModel, ModelPart
from .project import (
    Project, 
    ProjectConfiguration, 
    ProjectPart, 
    ProjectPartPrice, 
    ProjectStatistics,
    Notification,
    EmailTemplate,
    EmailLog,
    ProjectManualPart,
    PartsOrder,
    PartsOrderItem
)
# Import Ticket z osobnego pliku ticket.py
from .ticket import Ticket, TicketHistory
# Import modeli faktur
from .invoice import Invoice, InvoiceItem, ProjectFinancials
# Import modeli harmonogramu produkcji
from .production_schedule import (
    ProductionSchedule, 
    ProductionStage, 
    ProductionTemplate, 
    ProductionCalendar,
    TeamWorkload,
    ScheduleHistory
)
# NOWE - Import modeli ekip montażowych
from .assembly_team import (
    AssemblyTeam,
    AssemblyAssignment,
    AssemblyTeamAvailability
)

# Eksportuj wszystkie modele
__all__ = [
    'User', 'Role',
    'Supplier',
    'Part', 'PartCategory',
    'ChairModel', 'ModelPart',
    'Project', 'ProjectConfiguration', 'ProjectPart', 'ProjectPartPrice', 'ProjectStatistics',
    'Notification', 'EmailTemplate', 'EmailLog', 'ProjectManualPart',
    'PartsOrder', 'PartsOrderItem',
    'Ticket', 'TicketHistory',
    'Invoice', 'InvoiceItem', 'ProjectFinancials',
    'ProductionSchedule', 'ProductionStage', 'ProductionTemplate', 'ProductionCalendar', 
    'TeamWorkload', 'ScheduleHistory',
    # NOWE - Eksportuj modele ekip montażowych
    'AssemblyTeam', 'AssemblyAssignment', 'AssemblyTeamAvailability'
]