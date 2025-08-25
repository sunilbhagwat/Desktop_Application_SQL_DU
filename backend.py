# backend.py

import sqlite3
import pandas as pd
import pyodbc
import os
from sqlalchemy import create_engine
from datetime import datetime


DB_PATH = "saved_servers.db"

def init_db():
    """Initialize the SQLite database to store server details."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS servers (
            name TEXT PRIMARY KEY,
            server TEXT,
            username TEXT,
            password TEXT,
            database TEXT,
            schema TEXT
        )
    ''')
    conn.commit()
    conn.close()

def save_server_details(name, server, username, password, database, schema):
    """Save or update server details in the database."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT OR REPLACE INTO servers (name, server, username, password, database, schema)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (name, server, username, password, database, schema))
    conn.commit()
    conn.close()

def get_saved_servers():
    """Retrieve all saved server names."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT name FROM servers')
    servers = [row[0] for row in cursor.fetchall()]
    conn.close()
    return servers

def get_server_details(name):
    """Retrieve server details by name."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT server, username, password, database, schema FROM servers WHERE name = ?', (name,))
    result = cursor.fetchone()
    conn.close()
    return result

def connect_to_sql_server(server, username, password, database):
    """Attempt to connect to the SQL Server."""
    try:
        engine = create_engine(f'mssql+pyodbc://{username}:{password}@{server}/{database}?driver=ODBC+Driver+17+for+SQL+Server',#SQL+Server+Native+Client+11.0
                echo=False, fast_executemany=True)
        return True, engine
    except Exception as e:
        return False, str(e)

def get_data_from_sql_to_csv(schema,table_name, engine):
    chunksize = 100000
    current_datetime = datetime.now()
    current_datetime_stamp = current_datetime.strftime('%Y_%m_%d_%H_%M_%S_%f')
    sql = f"SELECT * FROM {schema}.{table_name}"
    print(f'\nDownloading Data from table: {table_name}')
    output_file = f"{table_name}_{current_datetime_stamp}.csv"
    first_chunk = True

    for chunk in pd.read_sql(sql, engine, chunksize=chunksize):
        print('next chunk....')
        chunk.to_csv(output_file, mode='a', index=False, header=first_chunk)
        first_chunk = False
    print('\ndata saved for: ', table_name)