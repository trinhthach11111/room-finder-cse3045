import os
import hashlib
from typing import List, Optional
from fastapi import FastAPI, HTTPException, File, UploadFile, Form
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import mysql.connector

from backend.db import get_db_connection

app = FastAPI(title="VJU Student Room Finder API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = "frontend/uploads"
IMAGE_DIR = "frontend/images"
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(IMAGE_DIR, exist_ok=True)

app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")
app.mount("/images", StaticFiles(directory=IMAGE_DIR), name="images")

# --- SCHEMAS ---
class ReviewSchema(BaseModel):
    room_id: int
    student_id: int
    safety_score: int
    quiet_score: int
    environment_score: int
    comment: str

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode('utf-8')).hexdigest()

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return hash_password(plain_password) == hashed_password

# --- TỰ ĐỘNG KHỞI TẠO CSDL VÀ DỮ LIỆU MẪU ---
@app.on_event("startup")
def startup_db_check():
    try:
        raw_conn = mysql.connector.connect(
            user="root",
            password="",
            unix_socket="/var/run/mysqld/mysqld.sock"
        )
        cursor = raw_conn.cursor()
        cursor.execute("CREATE DATABASE IF NOT EXISTS room_finder_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
        raw_conn.close()

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            fullname VARCHAR(100) NOT NULL,
            username VARCHAR(50) NOT NULL UNIQUE,
            email VARCHAR(100) NOT NULL UNIQUE,
            password_hash VARCHAR(255) NOT NULL,
            phone VARCHAR(20),
            role ENUM('student', 'landlord', 'admin') NOT NULL DEFAULT 'student',
            avatar_url VARCHAR(255) DEFAULT '/uploads/default-avatar.png',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS universities (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(150) NOT NULL,
            short_name VARCHAR(50) NOT NULL,
            latitude DECIMAL(10,8) NOT NULL,
            longitude DECIMAL(11,8) NOT NULL
        )
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS rooms (
            id INT AUTO_INCREMENT PRIMARY KEY,
            landlord_id INT NOT NULL,
            university_id INT NOT NULL,
            title VARCHAR(200) NOT NULL,
            price DECIMAL(10,2) NOT NULL,
            address VARCHAR(255) NOT NULL,
            distance_km DECIMAL(4,2) DEFAULT 1.0,
            area_sqm INT DEFAULT 20,
            description TEXT,
            image_url VARCHAR(255) DEFAULT '/images/default-room.jpg',
            is_available BOOLEAN DEFAULT TRUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (university_id) REFERENCES universities(id) ON DELETE CASCADE
        )
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS area_reviews (
            id INT AUTO_INCREMENT PRIMARY KEY,
            room_id INT NOT NULL,
            student_id INT NOT NULL,
            safety_score INT NOT NULL,
            quiet_score INT NOT NULL,
            environment_score INT NOT NULL,
            comment TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (room_id) REFERENCES rooms(id) ON DELETE CASCADE
        )
        """)

        cursor.execute("SELECT COUNT(*) FROM universities")
        if cursor.fetchone()[0] == 0:
            cursor.execute("""
            INSERT INTO universities (name, short_name, latitude, longitude) VALUES
            ('Trường Đại học Việt Nhật - Campus Hòa Lạc', 'VJU Hòa Lạc', 21.0064, 105.5332),
            ('Đại học Quốc gia Hà Nội - Cụm Hòa Lạc', 'VNU Hòa Lạc', 21.0035, 105.5301)
            """)

        cursor.execute("SELECT COUNT(*) FROM rooms")
        if cursor.fetchone()[0] == 0:
            cursor.execute("""
            INSERT INTO rooms (landlord_id, university_id, title, price, address, distance_km, area_sqm, description, image_url) VALUES
            (1, 1, 'Phòng trọ khép kín full nội thất gần VJU', 1800000, 'Thôn Tảo Mạch, Xã Thạch Hòa, Thạch Thất', 0.8, 22, 'Phòng mới xây, có điều hòa, nóng lạnh, wifi tốc độ cao.', '/images/default-room.jpg'),
            (1, 1, 'Chung cư mini sinh viên Hòa Lạc có thang máy', 2500000, 'Thôn Tân Xã, Huyện Thạch Thất', 1.5, 28, 'An ninh tốt, giờ giấc tự do, có bảo vệ 24/7.', '/images/default-room.jpg'),
            (2, 1, 'Phòng trọ giá rẻ cho sinh viên VJU/VNU', 1200000, 'Khu Cầu Tháng Chín, Hòa Lạc', 1.2, 18, 'Gần chợ, cổng trường, điện nước giá dân.', '/images/default-room.jpg')
            """)
            
            cursor.execute("""
            INSERT INTO area_reviews (room_id, student_id, safety_score, quiet_score, environment_score, comment) VALUES
            (1, 101, 5, 4, 5, 'Khu Tảo Mạch an ninh tốt, đèn đường sáng, gần trạm xe buýt.'),
            (1, 102, 4, 5, 4, 'Phòng yên tĩnh học bài rất tốt, chủ nhà thân thiện.'),
            (2, 103, 5, 5, 5, 'Chung cư mini an toàn, có camera giám sát và khóa vân tay.')
            """)

        conn.commit()
        cursor.close()
        conn.close()
        print(">>> [SUCCESS] CSDL room_finder_db đã khởi tạo hoàn tất!")
    except Exception as e:
        print(f">>> [WARNING] Khởi tạo CSDL: {e}")

@app.get("/health")
def health_check():
    return {"status": "ok", "app": "VJU Student Room Finder API"}

@app.get("/api/universities")
def get_universities():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM universities")
        unis = cursor.fetchall()
        for u in unis:
            u['latitude'] = float(u['latitude'])
            u['longitude'] = float(u['longitude'])
        return unis
    finally:
        cursor.close()
        conn.close()

@app.get("/api/rooms")
def get_rooms(
    university_id: Optional[int] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    search: Optional[str] = None
):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        sql = """
            SELECT r.id, r.landlord_id, r.university_id, r.title, r.price, r.address,
                   r.distance_km, r.area_sqm, r.description, r.image_url, r.is_available, r.created_at,
                   u.short_name AS uni_name,
                   COALESCE(AVG(ar.safety_score), 0) AS avg_safety,
                   COALESCE(AVG(ar.quiet_score), 0) AS avg_quiet,
                   COALESCE(AVG(ar.environment_score), 0) AS avg_env,
                   COUNT(ar.id) AS total_reviews
            FROM rooms r
            JOIN universities u ON r.university_id = u.id
            LEFT JOIN area_reviews ar ON r.id = ar.room_id
            WHERE r.is_available = TRUE
        """
        params = []
        if university_id:
            sql += " AND r.university_id = %s"
            params.append(university_id)
        if min_price:
            sql += " AND r.price >= %s"
            params.append(min_price)
        if max_price:
            sql += " AND r.price <= %s"
            params.append(max_price)
        if search and search.strip():
            sql += " AND (r.title LIKE %s OR r.address LIKE %s)"
            params.append(f"%{search.strip()}%")
            params.append(f"%{search.strip()}%")

        sql += """
            GROUP BY r.id, r.landlord_id, r.university_id, r.title, r.price, r.address,
                     r.distance_km, r.area_sqm, r.description, r.image_url, r.is_available, r.created_at, u.short_name
            ORDER BY r.created_at DESC
        """
        cursor.execute(sql, tuple(params))
        rooms = cursor.fetchall()
        
        # Chuyển đổi các kiểu dữ liệu Decimal và Datetime sang định dạng JSON chuẩn
        for r in rooms:
            r['price'] = float(r['price']) if r['price'] is not None else 0.0
            r['distance_km'] = float(r['distance_km']) if r['distance_km'] is not None else 0.0
            r['avg_safety'] = float(r['avg_safety'])
            r['avg_quiet'] = float(r['avg_quiet'])
            r['avg_env'] = float(r['avg_env'])
            r['created_at'] = str(r['created_at'])
            
        return rooms
    finally:
        cursor.close()
        conn.close()

# --- API ĐĂNG KÝ / ĐĂNG NHẬP ---
@app.post("/api/register")
async def register(
    fullname: str = Form(...),
    username: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    phone: str = Form(""),
    role: str = Form("student"),
    avatar: Optional[UploadFile] = File(None)
):
    avatar_url = "/uploads/default-avatar.png"
    if avatar and avatar.filename:
        safe_fn = f"{username}_{os.path.basename(avatar.filename)}"
        file_path = os.path.join(UPLOAD_DIR, safe_fn)
        contents = await avatar.read()
        with open(file_path, "wb") as f:
            f.write(contents)
        avatar_url = f"/uploads/{safe_fn}"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id FROM users WHERE username = %s OR email = %s", (username, email))
        if cursor.fetchone():
            raise HTTPException(status_code=400, detail="Tên đăng nhập hoặc Email đã tồn tại!")

        sql = "INSERT INTO users (fullname, username, email, password_hash, phone, role, avatar_url) VALUES (%s, %s, %s, %s, %s, %s, %s)"
        cursor.execute(sql, (fullname, username, email, hash_password(password), phone, role, avatar_url))
        conn.commit()
        return {"message": "Đăng ký thành công!"}
    finally:
        cursor.close()
        conn.close()

@app.post("/api/login")
def login(username: str = Form(...), password: str = Form(...)):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
        user = cursor.fetchone()
        if not user or not verify_password(password, user['password_hash']):
            raise HTTPException(status_code=401, detail="Tài khoản hoặc mật khẩu không chính xác!")
        return {
            "message": "Đăng nhập thành công!",
            "user": {
                "id": user['id'],
                "username": user['username'],
                "fullname": user['fullname'],
                "role": user['role'],
                "avatar_url": user['avatar_url']
            }
        }
    finally:
        cursor.close()
        conn.close()

# --- API CHỦ TRỌ ĐĂNG PHÒNG ---
@app.post("/api/rooms")
async def add_room(
    landlord_id: int = Form(...),
    university_id: int = Form(...),
    title: str = Form(...),
    price: float = Form(...),
    address: str = Form(...),
    distance_km: float = Form(1.0),
    area_sqm: int = Form(20),
    description: str = Form(""),
    image: Optional[UploadFile] = File(None)
):
    image_url = "/images/default-room.jpg"
    if image and image.filename:
        safe_fn = f"room_{landlord_id}_{os.path.basename(image.filename)}"
        file_path = os.path.join(IMAGE_DIR, safe_fn)
        contents = await image.read()
        with open(file_path, "wb") as f:
            f.write(contents)
        image_url = f"/images/{safe_fn}"

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        sql = """
            INSERT INTO rooms (landlord_id, university_id, title, price, address, distance_km, area_sqm, description, image_url)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        cursor.execute(sql, (landlord_id, university_id, title, price, address, distance_km, area_sqm, description, image_url))
        conn.commit()
        return {"message": "Đăng phòng trọ thành công!", "room_id": cursor.lastrowid}
    finally:
        cursor.close()
        conn.close()

# --- API ĐÁNH GIÁ AN NINH ---
@app.post("/api/reviews")
def add_review(review: ReviewSchema):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        sql = """
            INSERT INTO area_reviews (room_id, student_id, safety_score, quiet_score, environment_score, comment)
            VALUES (%s, %s, %s, %s, %s, %s)
        """
        cursor.execute(sql, (review.room_id, review.student_id, review.safety_score, review.quiet_score, review.environment_score, review.comment))
        conn.commit()
        return {"message": "Cảm ơn bạn đã gửi đánh giá khu trọ!"}
    finally:
        cursor.close()
        conn.close()

app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")