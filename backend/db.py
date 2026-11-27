import mysql.connector

def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",  # Điền mật khẩu MySQL VPS của bạn nếu có
        database="room_finder_db",
        autocommit=True
    )