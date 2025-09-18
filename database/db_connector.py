import mysql.connector
from mysql.connector import Error
import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from config_local import DB_CONFIG

def get_connection():
    """
    Establish and return a connection to the MySQL database.
    Uses credentials from config.py
    """
    try:
        conn = mysql.connector.connect(
            host=DB_CONFIG["host"],
            user=DB_CONFIG["user"],
            password=DB_CONFIG["password"],
            database=DB_CONFIG["database"]
        )
        if conn.is_connected():
            return conn
    except Error as e:
        print("❌ MySQL connection error:", e)
        return None

if __name__ == "__main__":
    conn = get_connection()
    if conn:
        print("✅ Connected to MySQL!")
        conn.close()
