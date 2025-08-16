import psycopg2
from werkzeug.security import generate_password_hash

# Dane nowego użytkownika
username = "nowy_admin"
email = "nowy_admin@example.com"
password = "haslo123"
role_name = "administrator"  # może być 'administrator', 'manager' lub 'worker'

# Połączenie z bazą danych
conn = psycopg2.connect(
    host="localhost",
    database="chair_production",
    user="postgres",
    password="P@$$w0rd100%",
    options="-c client_encoding=WIN1250"
)
conn.autocommit = True
cursor = conn.cursor()

# Generowanie hasha hasła
password_hash = generate_password_hash(password)

# Pobierz ID roli
cursor.execute("SELECT id FROM roles WHERE name = %s", (role_name,))
role_result = cursor.fetchone()

if role_result:
    role_id = role_result[0]
    
    # Sprawdź, czy użytkownik już istnieje
    cursor.execute("SELECT id FROM users WHERE username = %s", (username,))
    user_exists = cursor.fetchone()
    
    if not user_exists:
        # Dodaj użytkownika
        cursor.execute(
            "INSERT INTO users (username, email, password_hash, role_id) VALUES (%s, %s, %s, %s) RETURNING id",
            (username, email, password_hash, role_id)
        )
        user_id = cursor.fetchone()[0]
        print(f"Utworzono nowego użytkownika '{username}' z ID {user_id} i rolą '{role_name}'")
        print(f"Możesz zalogować się używając: {username} / {password}")
    else:
        print(f"Użytkownik '{username}' już istnieje")
else:
    print(f"Rola '{role_name}' nie istnieje")

# Zamknij połączenie
cursor.close()
conn.close()