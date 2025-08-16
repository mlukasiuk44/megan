import psycopg2
import getpass

# Parametry połączenia z podanymi danymi
db_name = "chair_production"
user = "postgres"  # możesz zmienić jeśli używasz innego użytkownika
password = "P@$$w0rd100%"  # Twoje hasło
host = "localhost"
port = "5432"

# Połącz się z bazą danych postgres (domyślna)
try:
    conn = psycopg2.connect(
        user=user,
        password=password,
        host=host,
        port=port,
        options="-c client_encoding=WIN1250"
    )
    conn.autocommit = True
    cursor = conn.cursor()
    print("Połączono z PostgreSQL")

    # Sprawdź, czy baza danych istnieje
    cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,))
    exists = cursor.fetchone()

    if not exists:
        # Utwórz bazę danych
        cursor.execute(f"CREATE DATABASE {db_name}")
        print(f"Baza danych '{db_name}' została utworzona")
    else:
        print(f"Baza danych '{db_name}' już istnieje")

    # Zamknij połączenie z bazą postgres
    cursor.close()
    conn.close()

    # Połącz się z utworzoną bazą danych
    conn = psycopg2.connect(
        database=db_name,
        user=user,
        password=password,
        host=host,
        port=port,
        options="-c client_encoding=WIN1250"
    )
    conn.autocommit = True
    cursor = conn.cursor()

    # Tabela roles
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS roles (
        id SERIAL PRIMARY KEY,
        name VARCHAR(50) NOT NULL UNIQUE
    )
    """)

    # Dodaj role
    cursor.execute("INSERT INTO roles (name) VALUES ('administrator') ON CONFLICT (name) DO NOTHING")
    cursor.execute("INSERT INTO roles (name) VALUES ('manager') ON CONFLICT (name) DO NOTHING")
    cursor.execute("INSERT INTO roles (name) VALUES ('worker') ON CONFLICT (name) DO NOTHING")

    # Tabela users
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id SERIAL PRIMARY KEY,
        username VARCHAR(50) NOT NULL UNIQUE,
        password_hash VARCHAR(255) NOT NULL,
        email VARCHAR(100) NOT NULL,
        role_id INTEGER REFERENCES roles(id),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Dodaj użytkowników
    # Hasło: admin123
    cursor.execute("""
    INSERT INTO users (username, email, password_hash, role_id)
    SELECT 'admin', 'admin@example.com', 
            'pbkdf2:sha256:260000$7BvLzTKN29QafGOz$4e08951f25a40031394261a068f88f066fbf296fb66cab81fbe2f095c9a10cea', 
            (SELECT id FROM roles WHERE name = 'administrator')
    WHERE NOT EXISTS (SELECT 1 FROM users WHERE username = 'admin')
    """)

    # Hasło: manager123
    cursor.execute("""
    INSERT INTO users (username, email, password_hash, role_id)
    SELECT 'manager', 'manager@example.com', 
            'pbkdf2:sha256:260000$Ul0ORZgnCYPvlzxW$5e40d0bf7eaf6bd44f6164d2cba902b3a05e50dfbcd5d0d25fb3afd5aaf0b748', 
            (SELECT id FROM roles WHERE name = 'manager')
    WHERE NOT EXISTS (SELECT 1 FROM users WHERE username = 'manager')
    """)

    # Hasło: worker123
    cursor.execute("""
    INSERT INTO users (username, email, password_hash, role_id)
    SELECT 'worker', 'worker@example.com', 
            'pbkdf2:sha256:260000$vkKjKMIkYbA6WRaM$bd38a1ed2e8fc4b68fa8f38af07e54ef35b68ac6b11b10389884fcd3bbae381e', 
            (SELECT id FROM roles WHERE name = 'worker')
    WHERE NOT EXISTS (SELECT 1 FROM users WHERE username = 'worker')
    """)

    # Utwórz pozostałe tabele
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS part_categories (
        id SERIAL PRIMARY KEY,
        name VARCHAR(100) NOT NULL UNIQUE
    )
    """)

    cursor.execute("INSERT INTO part_categories (name) VALUES ('Drewno') ON CONFLICT (name) DO NOTHING")
    cursor.execute("INSERT INTO part_categories (name) VALUES ('Metal') ON CONFLICT (name) DO NOTHING")
    cursor.execute("INSERT INTO part_categories (name) VALUES ('Pianka') ON CONFLICT (name) DO NOTHING")
    cursor.execute("INSERT INTO part_categories (name) VALUES ('Inne') ON CONFLICT (name) DO NOTHING")

    print("Inicjalizacja bazy danych zakończona.")
    print("Utworzeni użytkownicy:")
    print("- Administrator: admin / admin123")
    print("- Menedżer: manager / manager123")
    print("- Pracownik: worker / worker123")

    # Zamknij połączenie
    cursor.close()
    conn.close()

except Exception as e:
    print(f"Błąd podczas inicjalizacji bazy danych: {e}")