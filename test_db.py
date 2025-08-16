import psycopg2
import urllib.parse

def test_connection():
    """Testuje połączenie z bazą danych używając różnych metod."""
    
    # Parametry połączenia
    username = "postgres"
    password = "P@$$w0rd100%"
    host = "localhost"
    port = "5432"
    dbname = "chair_production"
    
    # Metoda 1: Bezpośrednie parametry
    try:
        print("Próba 1: Używanie bezpośrednich parametrów...")
        conn = psycopg2.connect(
            user=username,
            password=password,
            host=host,
            port=port,
            database=dbname,
            options="-c client_encoding=WIN1250"
        )
        print("  Sukces! Połączenie do bazy powiodło się.")
        conn.close()
    except Exception as e:
        print(f"  Błąd: {str(e)}")
    
    # Metoda 2: DSN string
    try:
        print("\nPróba 2: Używanie DSN string...")
        conn = psycopg2.connect(
            f"host={host} port={port} dbname={dbname} user={username} password={password}"
        )
        print("  Sukces! Połączenie do bazy powiodło się.")
        conn.close()
    except Exception as e:
        print(f"  Błąd: {str(e)}")
    
    # Metoda 3: URI format
    try:
        print("\nPróba 3: Używanie URI format...")
        # Zakoduj hasło, aby obsłużyć znaki specjalne
        encoded_password = urllib.parse.quote_plus(password)
        uri = f"postgresql://{username}:{encoded_password}@{host}:{port}/{dbname}"
        conn = psycopg2.connect(uri)
        print("  Sukces! Połączenie do bazy powiodło się.")
        print(f"  Użyty URI: {uri}")
        conn.close()
    except Exception as e:
        print(f"  Błąd: {str(e)}")
    
    # Metoda 4: URI format z parametrami
    try:
        print("\nPróba 4: Używanie URI format z parametrami...")
        # Zakoduj hasło, aby obsłużyć znaki specjalne
        encoded_password = urllib.parse.quote_plus(password)
        uri = f"postgresql://{username}:{encoded_password}@{host}:{port}/{dbname}?client_encoding=WIN1250"
        conn = psycopg2.connect(uri)
        print("  Sukces! Połączenie do bazy powiodło się.")
        print(f"  Użyty URI: {uri}")
        conn.close()
    except Exception as e:
        print(f"  Błąd: {str(e)}")

if __name__ == "__main__":
    test_connection()