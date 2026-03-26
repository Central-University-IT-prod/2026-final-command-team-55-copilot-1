#!/usr/bin/env python3
"""Seed the dairy farm API SQLite database with realistic test data."""

import sqlite3
import random
import os
from datetime import datetime, timedelta, timezone

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "farm.db")

COW_NAMES = [
    "Buryonka", "Zorka", "Milka", "Daisy", "Bella", "Rosa", "Marta", "Nyusha",
    "Dasha", "Masha", "Glasha", "Ryzhaya", "Snezhka", "Kalinka", "Malinka",
    "Tuchka", "Zvyozdochka", "Lastochka", "Romashka", "Kashtanka",
    "Belyanka", "Chernushka", "Pestruha", "Yagodka", "Vetka",
    "Laska", "Nochka", "Zoryushka", "Krasulya", "Lyubava",
]

BREEDS = ["Holstein", "Simmental", "Jersey", "Ayrshire", "Brown Swiss", "Kholmogory", "Yaroslavl"]

EMPLOYEE_NAMES = [
    "Ivan Petrov", "Sergei Kozlov", "Anna Sidorova", "Nikolai Volkov",
    "Elena Morozova", "Dmitry Orlov", "Tatiana Novikova", "Alexei Baranov",
    "Maria Kuznetsova", "Pavel Semenov",
]

ROLES = ["milker", "veterinarian", "manager", "feeder"]

FEED_TYPES = ["hay", "grain", "silage", "compound", "beet pulp", "mineral supplement"]

SUPPLIERS = ["AgroFeed LLC", "FarmSupply Co", "GreenFields", "RusFeed", "BioKorm"]

DIAGNOSES = [
    "Healthy, routine checkup", "Healthy, no issues", "Minor hoof wear",
    "Slight weight loss, diet adjusted", "Mastitis detected, treatment prescribed",
    "Healthy, vaccination administered", "Mild digestive issue", "Healthy, pregnant confirmed",
    "Skin irritation, topical treatment", "Healthy, good condition",
]

TREATMENTS = [
    None, None, None, "Hoof trimming scheduled", "Vitamin supplement B12",
    "Antibiotic course 5 days", "Mastitis ointment", "Diet change to high-protein",
    "Anti-inflammatory injection", "Calcium supplement",
]


def create_tables(conn: sqlite3.Connection):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS cows (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            breed TEXT NOT NULL,
            birth_date TEXT NOT NULL,
            weight_kg REAL NOT NULL,
            status TEXT DEFAULT 'healthy',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS milk_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cow_id INTEGER NOT NULL,
            liters REAL NOT NULL,
            fat_pct REAL NOT NULL,
            protein_pct REAL NOT NULL,
            session TEXT NOT NULL DEFAULT 'morning',
            recorded_at TEXT NOT NULL,
            FOREIGN KEY (cow_id) REFERENCES cows(id)
        );

        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            role TEXT NOT NULL,
            phone TEXT,
            hire_date TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS feed_inventory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            feed_type TEXT NOT NULL,
            quantity_kg REAL NOT NULL,
            price_per_kg REAL NOT NULL,
            supplier TEXT,
            expiry_date TEXT,
            received_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS vet_checks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cow_id INTEGER NOT NULL,
            employee_id INTEGER NOT NULL,
            diagnosis TEXT NOT NULL,
            treatment TEXT,
            check_date TEXT NOT NULL,
            next_checkup TEXT,
            FOREIGN KEY (cow_id) REFERENCES cows(id),
            FOREIGN KEY (employee_id) REFERENCES employees(id)
        );
    """)
    conn.commit()


def seed_cows(conn, count=30):
    cur = conn.cursor()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    used_names = set()

    for i in range(count):
        name = random.choice(COW_NAMES)
        if name in used_names:
            name = f"{name}-{i}"
        used_names.add(name)

        breed = random.choice(BREEDS)
        age_days = random.randint(365, 2500)
        birth_date = (now - timedelta(days=age_days)).strftime("%Y-%m-%d")
        weight = round(random.uniform(350, 700), 1)
        status = random.choices(["healthy", "sick", "dry"], weights=[80, 10, 10])[0]
        created_at = (now - timedelta(days=random.randint(1, 365))).isoformat()

        cur.execute(
            "INSERT INTO cows (name, breed, birth_date, weight_kg, status, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (name, breed, birth_date, weight, status, created_at),
        )
    conn.commit()
    return count


def seed_employees(conn):
    cur = conn.cursor()
    for i, name in enumerate(EMPLOYEE_NAMES):
        role = ROLES[i % len(ROLES)]
        phone = f"+7900{random.randint(1000000, 9999999)}"
        hire_date = (datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=random.randint(30, 1000))).strftime("%Y-%m-%d")
        cur.execute(
            "INSERT INTO employees (name, role, phone, hire_date) VALUES (?, ?, ?, ?)",
            (name, role, phone, hire_date),
        )
    conn.commit()
    return len(EMPLOYEE_NAMES)


def seed_milk_records(conn, days=60):
    cur = conn.cursor()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    cow_ids = [r[0] for r in cur.execute("SELECT id FROM cows WHERE status != 'dry'").fetchall()]
    count = 0

    for day_offset in range(days):
        date = now - timedelta(days=days - day_offset)
        for cow_id in cow_ids:
            for session in ["morning", "evening"]:
                if random.random() < 0.9:  # 90% chance of record
                    liters = round(random.uniform(8, 35), 1)
                    fat = round(random.uniform(2.5, 5.5), 1)
                    protein = round(random.uniform(2.8, 4.2), 1)
                    recorded_at = date.replace(
                        hour=6 if session == "morning" else 18,
                        minute=random.randint(0, 59),
                    ).isoformat()
                    cur.execute(
                        "INSERT INTO milk_records (cow_id, liters, fat_pct, protein_pct, session, recorded_at) VALUES (?, ?, ?, ?, ?, ?)",
                        (cow_id, liters, fat, protein, session, recorded_at),
                    )
                    count += 1
    conn.commit()
    return count


def seed_feed(conn):
    cur = conn.cursor()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    count = 0
    for _ in range(15):
        feed_type = random.choice(FEED_TYPES)
        quantity = round(random.uniform(100, 2000), 1)
        price = round(random.uniform(5, 50), 2)
        supplier = random.choice(SUPPLIERS)
        expiry = (now + timedelta(days=random.randint(30, 365))).strftime("%Y-%m-%d")
        received = (now - timedelta(days=random.randint(1, 60))).isoformat()
        cur.execute(
            "INSERT INTO feed_inventory (feed_type, quantity_kg, price_per_kg, supplier, expiry_date, received_at) VALUES (?, ?, ?, ?, ?, ?)",
            (feed_type, quantity, price, supplier, expiry, received),
        )
        count += 1
    conn.commit()
    return count


def seed_vet_checks(conn):
    cur = conn.cursor()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    cow_ids = [r[0] for r in cur.execute("SELECT id FROM cows").fetchall()]
    vet_ids = [r[0] for r in cur.execute("SELECT id FROM employees WHERE role = 'veterinarian'").fetchall()]
    if not vet_ids:
        vet_ids = [1]
    count = 0

    for cow_id in cow_ids:
        num_checks = random.randint(1, 4)
        for _ in range(num_checks):
            vet_id = random.choice(vet_ids)
            diagnosis = random.choice(DIAGNOSES)
            treatment = random.choice(TREATMENTS)
            check_date = (now - timedelta(days=random.randint(1, 180))).isoformat()
            next_check = (now + timedelta(days=random.randint(14, 90))).strftime("%Y-%m-%d") if random.random() < 0.7 else None
            cur.execute(
                "INSERT INTO vet_checks (cow_id, employee_id, diagnosis, treatment, check_date, next_checkup) VALUES (?, ?, ?, ?, ?, ?)",
                (cow_id, vet_id, diagnosis, treatment, check_date, next_check),
            )
            count += 1
    conn.commit()
    return count


def main():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
        print(f"Removed existing database: {DB_PATH}")

    conn = sqlite3.connect(DB_PATH)
    print("Creating tables...")
    create_tables(conn)

    print("Seeding cows...")
    n = seed_cows(conn)
    print(f"  -> {n} cows created")

    print("Seeding employees...")
    n = seed_employees(conn)
    print(f"  -> {n} employees created")

    print("Seeding milk records...")
    n = seed_milk_records(conn)
    print(f"  -> {n} milk records created")

    print("Seeding feed inventory...")
    n = seed_feed(conn)
    print(f"  -> {n} feed batches created")

    print("Seeding vet checks...")
    n = seed_vet_checks(conn)
    print(f"  -> {n} vet checks created")

    conn.close()
    print(f"\nDatabase seeded successfully at {DB_PATH}")


if __name__ == "__main__":
    main()
