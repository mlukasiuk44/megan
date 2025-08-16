-- Migracja dla PostgreSQL - dodanie pola element do części

BEGIN;

-- Dodaj kolumnę element do tabeli parts
ALTER TABLE IF EXISTS public.parts 
ADD COLUMN IF NOT EXISTS element character varying(50) DEFAULT 'inne';

-- Dodaj kolumnę element do tabeli project_manual_parts
ALTER TABLE IF EXISTS public.project_manual_parts 
ADD COLUMN IF NOT EXISTS element character varying(50) DEFAULT 'inne';

-- Dodaj kolumny do śledzenia zamówień jeśli nie istnieją
ALTER TABLE IF EXISTS public.project_parts 
ADD COLUMN IF NOT EXISTS ordered_quantity integer DEFAULT 0;

ALTER TABLE IF EXISTS public.project_parts 
ADD COLUMN IF NOT EXISTS selected_for_order boolean DEFAULT false;

ALTER TABLE IF EXISTS public.project_manual_parts 
ADD COLUMN IF NOT EXISTS ordered_quantity integer DEFAULT 0;

ALTER TABLE IF EXISTS public.project_manual_parts 
ADD COLUMN IF NOT EXISTS selected_for_order boolean DEFAULT false;

-- Dodaj indeksy dla lepszej wydajności
CREATE INDEX IF NOT EXISTS idx_parts_element ON public.parts(element);
CREATE INDEX IF NOT EXISTS idx_project_manual_parts_element ON public.project_manual_parts(element);

-- Dodaj komentarze do kolumn
COMMENT ON COLUMN public.parts.element IS 'Element krzesła: oparcie, siedzisko, noga, dodatki, inne';
COMMENT ON COLUMN public.project_manual_parts.element IS 'Element krzesła: oparcie, siedzisko, noga, dodatki, inne';
COMMENT ON COLUMN public.project_parts.ordered_quantity IS 'Ilość zamówiona u dostawcy';
COMMENT ON COLUMN public.project_parts.selected_for_order IS 'Czy część jest zaznaczona do zamówienia zbiorczego';
COMMENT ON COLUMN public.project_manual_parts.ordered_quantity IS 'Ilość zamówiona u dostawcy';
COMMENT ON COLUMN public.project_manual_parts.selected_for_order IS 'Czy część jest zaznaczona do zamówienia zbiorczego';

COMMIT; 