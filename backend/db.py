import mysql.connector

def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="room_user",
        password="123456",
        database="room_finder_db",
        autocommit=True
    )