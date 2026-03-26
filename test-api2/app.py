#!/usr/bin/env python3
"""
Dairy Farm API

A FastAPI-based dairy farm management service providing endpoints for managing
cows, milk production records, employees, feed inventory, and veterinary checkups.
Uses SQLite for persistence.
"""

import os
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "farm.db")


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def rows_to_list(rows) -> list:
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------

class CowCreate(BaseModel):
    name: str = Field(..., description="Cow's name or tag", examples=["Buryonka"])
    breed: str = Field(..., description="Breed of the cow", examples=["Holstein"])
    birth_date: str = Field(..., description="Birth date (YYYY-MM-DD)", examples=["2021-04-15"])
    weight_kg: float = Field(..., description="Current weight in kg", examples=[550.0])
    status: str = Field("healthy", description="Health status", examples=["healthy", "sick", "dry"])


class MilkRecordCreate(BaseModel):
    cow_id: int = Field(..., description="ID of the cow")
    liters: float = Field(..., description="Liters of milk produced", examples=[28.5])
    fat_pct: float = Field(..., description="Fat percentage", examples=[3.8])
    protein_pct: float = Field(..., description="Protein percentage", examples=[3.2])
    session: str = Field("morning", description="Milking session", examples=["morning", "evening"])


class EmployeeCreate(BaseModel):
    name: str = Field(..., description="Employee full name", examples=["Ivan Petrov"])
    role: str = Field(..., description="Job role", examples=["milker", "veterinarian", "manager", "feeder"])
    phone: str = Field(..., description="Phone number", examples=["+79001234567"])
    hire_date: str = Field(..., description="Hire date (YYYY-MM-DD)", examples=["2023-01-15"])


class FeedCreate(BaseModel):
    feed_type: str = Field(..., description="Type of feed", examples=["hay", "grain", "silage", "compound"])
    quantity_kg: float = Field(..., description="Quantity in kg", examples=[500.0])
    price_per_kg: float = Field(..., description="Price per kg in RUB", examples=[12.50])
    supplier: str = Field(..., description="Supplier name", examples=["AgroFeed LLC"])
    expiry_date: str = Field(..., description="Expiry date (YYYY-MM-DD)", examples=["2026-09-01"])


class VetCheckCreate(BaseModel):
    cow_id: int = Field(..., description="ID of the cow")
    employee_id: int = Field(..., description="ID of the veterinarian")
    diagnosis: str = Field(..., description="Diagnosis or checkup result", examples=["Healthy, routine checkup"])
    treatment: Optional[str] = Field(None, description="Prescribed treatment", examples=["Vitamin supplement B12"])
    next_checkup: Optional[str] = Field(None, description="Next scheduled checkup (YYYY-MM-DD)", examples=["2026-04-15"])


# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Dairy Farm API",
    description=(
        "API for managing a dairy farm: cows, milk production tracking, "
        "employees, feed inventory, and veterinary checkups."
    ),
    version="1.0.0",
    servers=[{"url": "http://test-api2:9001", "description": "Docker internal"}],
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    if not os.path.exists(DB_PATH):
        import subprocess
        import sys
        subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "seed.py")], check=True)


# =====================================================================
# COWS
# =====================================================================

@app.get(
    "/api/cows",
    tags=["Cows"],
    summary="List all cows",
    description="Returns all cows with filtering by breed, status, and pagination.",
)
def list_cows(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    breed: Optional[str] = Query(None, description="Filter by breed"),
    status: Optional[str] = Query(None, description="Filter by status (healthy/sick/dry)"),
):
    db = get_db()
    conditions, params = [], []
    if breed:
        conditions.append("breed = ?")
        params.append(breed)
    if status:
        conditions.append("status = ?")
        params.append(status)
    where = "WHERE " + " AND ".join(conditions) if conditions else ""
    total = db.execute(f"SELECT COUNT(*) as cnt FROM cows {where}", params).fetchone()["cnt"]
    offset = (page - 1) * page_size
    rows = db.execute(f"SELECT * FROM cows {where} ORDER BY id LIMIT ? OFFSET ?", params + [page_size, offset]).fetchall()
    db.close()
    return {"cows": rows_to_list(rows), "pagination": {"page": page, "page_size": page_size, "total": total, "pages": (total + page_size - 1) // page_size}}


@app.get("/api/cows/{cow_id}", tags=["Cows"], summary="Get cow details")
def get_cow(cow_id: int):
    db = get_db()
    row = db.execute("SELECT * FROM cows WHERE id = ?", (cow_id,)).fetchone()
    if not row:
        db.close()
        raise HTTPException(404, "Cow not found")
    d = dict(row)
    # Recent milk production
    milk = db.execute(
        "SELECT * FROM milk_records WHERE cow_id = ? ORDER BY recorded_at DESC LIMIT 10", (cow_id,)
    ).fetchall()
    d["recent_milk"] = rows_to_list(milk)
    # Last vet check
    vet = db.execute(
        "SELECT * FROM vet_checks WHERE cow_id = ? ORDER BY check_date DESC LIMIT 1", (cow_id,)
    ).fetchone()
    d["last_vet_check"] = dict(vet) if vet else None
    db.close()
    return d


@app.post("/api/cows", tags=["Cows"], summary="Register a new cow", status_code=201)
def create_cow(body: CowCreate):
    db = get_db()
    now = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
    cur = db.execute(
        "INSERT INTO cows (name, breed, birth_date, weight_kg, status, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (body.name, body.breed, body.birth_date, body.weight_kg, body.status, now),
    )
    db.commit()
    cow_id = cur.lastrowid
    db.close()
    return {"id": cow_id, "name": body.name, "breed": body.breed, "status": body.status}


@app.delete("/api/cows/{cow_id}", tags=["Cows"], summary="Remove a cow from the herd")
def delete_cow(cow_id: int):
    db = get_db()
    row = db.execute("SELECT id FROM cows WHERE id = ?", (cow_id,)).fetchone()
    if not row:
        db.close()
        raise HTTPException(404, "Cow not found")
    db.execute("DELETE FROM cows WHERE id = ?", (cow_id,))
    db.commit()
    db.close()
    return {"deleted": cow_id}


# =====================================================================
# MILK PRODUCTION
# =====================================================================

@app.get("/api/milk", tags=["Milk Production"], summary="List milk production records")
def list_milk(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    cow_id: Optional[int] = Query(None, description="Filter by cow ID"),
    session: Optional[str] = Query(None, description="Filter by session (morning/evening)"),
    date_from: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    date_to: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
):
    db = get_db()
    conditions, params = [], []
    if cow_id:
        conditions.append("m.cow_id = ?")
        params.append(cow_id)
    if session:
        conditions.append("m.session = ?")
        params.append(session)
    if date_from:
        conditions.append("m.recorded_at >= ?")
        params.append(date_from)
    if date_to:
        conditions.append("m.recorded_at <= ?")
        params.append(date_to + " 23:59:59")
    where = "WHERE " + " AND ".join(conditions) if conditions else ""
    total = db.execute(f"SELECT COUNT(*) as cnt FROM milk_records m {where}", params).fetchone()["cnt"]
    offset = (page - 1) * page_size
    rows = db.execute(
        f"SELECT m.*, c.name as cow_name FROM milk_records m LEFT JOIN cows c ON m.cow_id = c.id {where} ORDER BY m.recorded_at DESC LIMIT ? OFFSET ?",
        params + [page_size, offset],
    ).fetchall()
    db.close()
    return {"records": rows_to_list(rows), "pagination": {"page": page, "page_size": page_size, "total": total, "pages": (total + page_size - 1) // page_size}}


@app.post("/api/milk", tags=["Milk Production"], summary="Add a milk production record", status_code=201)
def create_milk_record(body: MilkRecordCreate):
    db = get_db()
    cow = db.execute("SELECT id FROM cows WHERE id = ?", (body.cow_id,)).fetchone()
    if not cow:
        db.close()
        raise HTTPException(404, "Cow not found")
    now = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
    cur = db.execute(
        "INSERT INTO milk_records (cow_id, liters, fat_pct, protein_pct, session, recorded_at) VALUES (?, ?, ?, ?, ?, ?)",
        (body.cow_id, body.liters, body.fat_pct, body.protein_pct, body.session, now),
    )
    db.commit()
    record_id = cur.lastrowid
    db.close()
    return {"id": record_id, "cow_id": body.cow_id, "liters": body.liters, "session": body.session}


@app.get("/api/milk/stats", tags=["Milk Production"], summary="Get milk production statistics")
def milk_stats(days: int = Query(30, description="Number of days to aggregate")):
    db = get_db()
    cutoff = (datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=days)).isoformat()
    stats = db.execute(
        """SELECT
            COUNT(*) as total_records,
            SUM(liters) as total_liters,
            AVG(liters) as avg_liters_per_session,
            AVG(fat_pct) as avg_fat,
            AVG(protein_pct) as avg_protein,
            MAX(liters) as max_liters,
            MIN(liters) as min_liters
        FROM milk_records WHERE recorded_at >= ?""",
        (cutoff,),
    ).fetchone()

    by_cow = db.execute(
        """SELECT c.id, c.name, c.breed,
            SUM(m.liters) as total_liters,
            AVG(m.liters) as avg_liters,
            COUNT(m.id) as sessions
        FROM milk_records m JOIN cows c ON m.cow_id = c.id
        WHERE m.recorded_at >= ?
        GROUP BY c.id ORDER BY total_liters DESC LIMIT 10""",
        (cutoff,),
    ).fetchall()
    db.close()

    return {
        "period_days": days,
        "total_records": stats["total_records"] or 0,
        "total_liters": round(stats["total_liters"] or 0, 1),
        "avg_liters_per_session": round(stats["avg_liters_per_session"] or 0, 1),
        "avg_fat_pct": round(stats["avg_fat"] or 0, 2),
        "avg_protein_pct": round(stats["avg_protein"] or 0, 2),
        "max_liters": stats["max_liters"] or 0,
        "min_liters": stats["min_liters"] or 0,
        "top_cows": rows_to_list(by_cow),
    }


# =====================================================================
# EMPLOYEES
# =====================================================================

@app.get("/api/employees", tags=["Employees"], summary="List all employees")
def list_employees(role: Optional[str] = Query(None, description="Filter by role")):
    db = get_db()
    if role:
        rows = db.execute("SELECT * FROM employees WHERE role = ? ORDER BY name", (role,)).fetchall()
    else:
        rows = db.execute("SELECT * FROM employees ORDER BY name").fetchall()
    db.close()
    return rows_to_list(rows)


@app.get("/api/employees/{employee_id}", tags=["Employees"], summary="Get employee details")
def get_employee(employee_id: int):
    db = get_db()
    row = db.execute("SELECT * FROM employees WHERE id = ?", (employee_id,)).fetchone()
    if not row:
        db.close()
        raise HTTPException(404, "Employee not found")
    d = dict(row)
    # Count vet checks performed (if veterinarian)
    checks = db.execute("SELECT COUNT(*) as cnt FROM vet_checks WHERE employee_id = ?", (employee_id,)).fetchone()["cnt"]
    d["vet_checks_performed"] = checks
    db.close()
    return d


@app.post("/api/employees", tags=["Employees"], summary="Hire a new employee", status_code=201)
def create_employee(body: EmployeeCreate):
    db = get_db()
    cur = db.execute(
        "INSERT INTO employees (name, role, phone, hire_date) VALUES (?, ?, ?, ?)",
        (body.name, body.role, body.phone, body.hire_date),
    )
    db.commit()
    emp_id = cur.lastrowid
    db.close()
    return {"id": emp_id, "name": body.name, "role": body.role}


# =====================================================================
# FEED INVENTORY
# =====================================================================

@app.get("/api/feed", tags=["Feed"], summary="List feed inventory")
def list_feed(feed_type: Optional[str] = Query(None, description="Filter by feed type")):
    db = get_db()
    if feed_type:
        rows = db.execute("SELECT * FROM feed_inventory WHERE feed_type = ? ORDER BY expiry_date", (feed_type,)).fetchall()
    else:
        rows = db.execute("SELECT * FROM feed_inventory ORDER BY expiry_date").fetchall()
    db.close()
    return rows_to_list(rows)


@app.post("/api/feed", tags=["Feed"], summary="Add feed to inventory", status_code=201)
def create_feed(body: FeedCreate):
    db = get_db()
    now = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
    cur = db.execute(
        "INSERT INTO feed_inventory (feed_type, quantity_kg, price_per_kg, supplier, expiry_date, received_at) VALUES (?, ?, ?, ?, ?, ?)",
        (body.feed_type, body.quantity_kg, body.price_per_kg, body.supplier, body.expiry_date, now),
    )
    db.commit()
    feed_id = cur.lastrowid
    db.close()
    return {"id": feed_id, "feed_type": body.feed_type, "quantity_kg": body.quantity_kg}


@app.get("/api/feed/summary", tags=["Feed"], summary="Feed inventory summary")
def feed_summary():
    db = get_db()
    rows = db.execute(
        """SELECT feed_type,
            SUM(quantity_kg) as total_kg,
            AVG(price_per_kg) as avg_price,
            SUM(quantity_kg * price_per_kg) as total_value,
            COUNT(*) as batches
        FROM feed_inventory GROUP BY feed_type ORDER BY total_kg DESC"""
    ).fetchall()
    total_value = sum(r["total_value"] for r in rows)
    db.close()
    return {
        "by_type": [{"feed_type": r["feed_type"], "total_kg": round(r["total_kg"], 1), "avg_price": round(r["avg_price"], 2), "total_value": round(r["total_value"], 2), "batches": r["batches"]} for r in rows],
        "grand_total_value": round(total_value, 2),
    }


# =====================================================================
# VET CHECKS
# =====================================================================

@app.get("/api/vet-checks", tags=["Veterinary"], summary="List veterinary checkups")
def list_vet_checks(
    cow_id: Optional[int] = Query(None, description="Filter by cow ID"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    db = get_db()
    conditions, params = [], []
    if cow_id:
        conditions.append("v.cow_id = ?")
        params.append(cow_id)
    where = "WHERE " + " AND ".join(conditions) if conditions else ""
    total = db.execute(f"SELECT COUNT(*) as cnt FROM vet_checks v {where}", params).fetchone()["cnt"]
    offset = (page - 1) * page_size
    rows = db.execute(
        f"""SELECT v.*, c.name as cow_name, e.name as vet_name
            FROM vet_checks v
            LEFT JOIN cows c ON v.cow_id = c.id
            LEFT JOIN employees e ON v.employee_id = e.id
            {where} ORDER BY v.check_date DESC LIMIT ? OFFSET ?""",
        params + [page_size, offset],
    ).fetchall()
    db.close()
    return {"checks": rows_to_list(rows), "pagination": {"page": page, "page_size": page_size, "total": total, "pages": (total + page_size - 1) // page_size}}


@app.post("/api/vet-checks", tags=["Veterinary"], summary="Record a vet checkup", status_code=201)
def create_vet_check(body: VetCheckCreate):
    db = get_db()
    cow = db.execute("SELECT id FROM cows WHERE id = ?", (body.cow_id,)).fetchone()
    if not cow:
        db.close()
        raise HTTPException(404, "Cow not found")
    emp = db.execute("SELECT id FROM employees WHERE id = ?", (body.employee_id,)).fetchone()
    if not emp:
        db.close()
        raise HTTPException(404, "Employee not found")
    now = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
    cur = db.execute(
        "INSERT INTO vet_checks (cow_id, employee_id, diagnosis, treatment, check_date, next_checkup) VALUES (?, ?, ?, ?, ?, ?)",
        (body.cow_id, body.employee_id, body.diagnosis, body.treatment, now, body.next_checkup),
    )
    db.commit()
    check_id = cur.lastrowid
    if body.diagnosis.lower() in ("sick", "ill", "infection", "mastitis"):
        db.execute("UPDATE cows SET status = 'sick' WHERE id = ?", (body.cow_id,))
        db.commit()
    db.close()
    return {"id": check_id, "cow_id": body.cow_id, "diagnosis": body.diagnosis}


# =====================================================================
# DASHBOARD
# =====================================================================

@app.get("/api/dashboard", tags=["Dashboard"], summary="Farm dashboard overview")
def dashboard():
    db = get_db()
    total_cows = db.execute("SELECT COUNT(*) as cnt FROM cows").fetchone()["cnt"]
    healthy = db.execute("SELECT COUNT(*) as cnt FROM cows WHERE status = 'healthy'").fetchone()["cnt"]
    sick = db.execute("SELECT COUNT(*) as cnt FROM cows WHERE status = 'sick'").fetchone()["cnt"]
    dry = db.execute("SELECT COUNT(*) as cnt FROM cows WHERE status = 'dry'").fetchone()["cnt"]

    today = datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%d")
    today_milk = db.execute(
        "SELECT SUM(liters) as total FROM milk_records WHERE recorded_at >= ?", (today,)
    ).fetchone()["total"] or 0

    week_ago = (datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=7)).isoformat()
    week_milk = db.execute(
        "SELECT SUM(liters) as total FROM milk_records WHERE recorded_at >= ?", (week_ago,)
    ).fetchone()["total"] or 0

    employees = db.execute("SELECT COUNT(*) as cnt FROM employees").fetchone()["cnt"]

    feed_value = db.execute("SELECT SUM(quantity_kg * price_per_kg) as val FROM feed_inventory").fetchone()["val"] or 0

    db.close()
    return {
        "herd": {"total": total_cows, "healthy": healthy, "sick": sick, "dry": dry},
        "milk": {"today_liters": round(today_milk, 1), "week_liters": round(week_milk, 1)},
        "employees": employees,
        "feed_inventory_value": round(feed_value, 2),
    }
