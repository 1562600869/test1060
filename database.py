import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), 'motorboat.db')

VALID_STATUSES = ('可用', '使用中', '维保', '停用')
VALID_LICENSE_TYPES = ('A类', 'B类', 'C类', '无证体验')
VALID_PURPOSES = ('娱乐', '训练', '比赛')
VALID_MAINTENANCE_TYPES = ('日检', '月检', '大修', '故障维修')

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS motorboats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            model TEXT NOT NULL,
            horsepower INTEGER NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('可用', '使用中', '维保', '停用'))
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nickname TEXT NOT NULL,
            phone TEXT NOT NULL,
            license_type TEXT NOT NULL CHECK(license_type IN ('A类', 'B类', 'C类', '无证体验'))
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS reservations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            member_id INTEGER NOT NULL,
            motorboat_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,
            purpose TEXT NOT NULL CHECK(purpose IN ('娱乐', '训练', '比赛')),
            FOREIGN KEY (member_id) REFERENCES members(id),
            FOREIGN KEY (motorboat_id) REFERENCES motorboats(id)
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS maintenance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            motorboat_id INTEGER NOT NULL,
            maintenance_type TEXT NOT NULL CHECK(maintenance_type IN ('日检', '月检', '大修', '故障维修')),
            date TEXT NOT NULL,
            cost INTEGER NOT NULL,
            FOREIGN KEY (motorboat_id) REFERENCES motorboats(id)
        )
    ''')

    conn.commit()
    conn.close()

def validate_status(status):
    if status not in VALID_STATUSES:
        raise ValueError(f'无效的状态值: {status}，有效值为: {VALID_STATUSES}')

def validate_license_type(license_type):
    if license_type not in VALID_LICENSE_TYPES:
        raise ValueError(f'无效的驾照类型: {license_type}，有效值为: {VALID_LICENSE_TYPES}')

def validate_purpose(purpose):
    if purpose not in VALID_PURPOSES:
        raise ValueError(f'无效的用途: {purpose}，有效值为: {VALID_PURPOSES}')

def validate_maintenance_type(maintenance_type):
    if maintenance_type not in VALID_MAINTENANCE_TYPES:
        raise ValueError(f'无效的维保类型: {maintenance_type}，有效值为: {VALID_MAINTENANCE_TYPES}')

def create_motorboat(name, model, horsepower, status):
    validate_status(status)
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO motorboats (name, model, horsepower, status) VALUES (?, ?, ?, ?)',
        (name, model, horsepower, status)
    )
    conn.commit()
    boat_id = cursor.lastrowid
    conn.close()
    return boat_id

def get_all_motorboats():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM motorboats')
    boats = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return boats

def update_motorboat(boat_id, name, model, horsepower, status):
    validate_status(status)
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        'UPDATE motorboats SET name=?, model=?, horsepower=?, status=? WHERE id=?',
        (name, model, horsepower, status, boat_id)
    )
    conn.commit()
    affected = cursor.rowcount
    conn.close()
    return affected

def delete_motorboat(boat_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM motorboats WHERE id=?', (boat_id,))
    conn.commit()
    affected = cursor.rowcount
    conn.close()
    return affected

def create_member(nickname, phone, license_type):
    validate_license_type(license_type)
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO members (nickname, phone, license_type) VALUES (?, ?, ?)',
        (nickname, phone, license_type)
    )
    conn.commit()
    member_id = cursor.lastrowid
    conn.close()
    return member_id

def get_all_members():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM members')
    members = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return members

def update_member(member_id, nickname, phone, license_type):
    validate_license_type(license_type)
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        'UPDATE members SET nickname=?, phone=?, license_type=? WHERE id=?',
        (nickname, phone, license_type, member_id)
    )
    conn.commit()
    affected = cursor.rowcount
    conn.close()
    return affected

def delete_member(member_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM members WHERE id=?', (member_id,))
    conn.commit()
    affected = cursor.rowcount
    conn.close()
    return affected

def check_time_conflict(cursor, motorboat_id, date, start_time, end_time, exclude_id=None):
    if exclude_id:
        cursor.execute('''
            SELECT * FROM reservations 
            WHERE motorboat_id=? AND date=? AND id != ?
            AND ((start_time < ? AND end_time > ?) 
                 OR (start_time < ? AND end_time > ?)
                 OR (start_time >= ? AND end_time <= ?))
        ''', (motorboat_id, date, exclude_id, end_time, start_time, end_time, start_time, start_time, end_time))
    else:
        cursor.execute('''
            SELECT * FROM reservations 
            WHERE motorboat_id=? AND date=?
            AND ((start_time < ? AND end_time > ?) 
                 OR (start_time < ? AND end_time > ?)
                 OR (start_time >= ? AND end_time <= ?))
        ''', (motorboat_id, date, end_time, start_time, end_time, start_time, start_time, end_time))
    return [dict(row) for row in cursor.fetchall()]

def create_reservation(member_id, motorboat_id, date, start_time, end_time, purpose):
    validate_purpose(purpose)
    conn = get_connection()
    conn.isolation_level = 'EXCLUSIVE'
    cursor = conn.cursor()
    
    try:
        cursor.execute('BEGIN EXCLUSIVE TRANSACTION')
        
        cursor.execute('SELECT status FROM motorboats WHERE id=?', (motorboat_id,))
        boat = cursor.fetchone()
        if not boat:
            conn.rollback()
            conn.close()
            return None, '摩托艇不存在'
        if boat['status'] != '可用':
            conn.rollback()
            conn.close()
            return None, f'摩托艇状态为「{boat["status"]}」，无法预约'
        
        conflicts = check_time_conflict(cursor, motorboat_id, date, start_time, end_time)
        if conflicts:
            conn.rollback()
            conn.close()
            return None, '时间冲突'
        
        cursor.execute(
            'INSERT INTO reservations (member_id, motorboat_id, date, start_time, end_time, purpose) VALUES (?, ?, ?, ?, ?, ?)',
            (member_id, motorboat_id, date, start_time, end_time, purpose)
        )
        reservation_id = cursor.lastrowid
        
        conn.commit()
        conn.close()
        return reservation_id, None
    except Exception as e:
        conn.rollback()
        conn.close()
        return None, str(e)

def get_all_reservations():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT r.*, m.nickname as member_name, b.name as boat_name 
        FROM reservations r
        JOIN members m ON r.member_id = m.id
        JOIN motorboats b ON r.motorboat_id = b.id
        ORDER BY r.date DESC, r.start_time DESC
    ''')
    reservations = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return reservations

def delete_reservation(reservation_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM reservations WHERE id=?', (reservation_id,))
    conn.commit()
    affected = cursor.rowcount
    conn.close()
    return affected

def create_maintenance(motorboat_id, maintenance_type, date, cost):
    validate_maintenance_type(maintenance_type)
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO maintenance (motorboat_id, maintenance_type, date, cost) VALUES (?, ?, ?, ?)',
        (motorboat_id, maintenance_type, date, cost)
    )
    conn.commit()
    maintenance_id = cursor.lastrowid
    conn.close()
    return maintenance_id

def get_all_maintenance():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT m.*, b.name as boat_name 
        FROM maintenance m
        JOIN motorboats b ON m.motorboat_id = b.id
        ORDER BY m.date DESC
    ''')
    records = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return records

def delete_maintenance(maintenance_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM maintenance WHERE id=?', (maintenance_id,))
    conn.commit()
    affected = cursor.rowcount
    conn.close()
    return affected
