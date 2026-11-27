import mysql.connector

def get_db_connection():
    return mysql.connector.connect(
        user="root",
        password="",
        database="room_finder_db",
        unix_socket="/var/run/mysqld/mysqld.sock",
        autocommit=True
    )