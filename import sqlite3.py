import sqlite3

# Function to initialize the database and create the table if it doesn't exist
def init_db():
    conn = sqlite3.connect("server_details.db")
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS servers (
            name TEXT PRIMARY KEY,
            server TEXT,
            username TEXT,
            password TEXT,
            database TEXT,
            schema TEXT
        )
    """)
    conn.commit()
    conn.close()

# Function to save or update server details
def save_server_details(name, server, username, password, database, schema):
    conn = sqlite3.connect("server_details.db")
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO servers (name, server, username, password, database, schema)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(name) DO UPDATE SET
            server=excluded.server,
            username=excluded.username,
            password=excluded.password,
            database=excluded.database,
            schema=excluded.schema
    """, (name, server, username, password, database, schema))
    conn.commit()
    conn.close()

# Initialize the database
init_db()

# Example usage
save_server_details(
    name="TestServer",
    server="localhost",
    username="admin",
    password="password123",
    database="TestDB",
    schema="dbo"
)

# Verify saved data
conn = sqlite3.connect("server_details.db")
cursor = conn.cursor()
cursor.execute("SELECT * FROM servers")
rows = cursor.fetchall()
conn.close()

rows