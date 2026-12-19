from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import psycopg2
import os
from pathlib import Path


def load_env_file():
    env_path = Path(__file__).resolve().with_name(".env")
    if not env_path.exists():
        return

    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


load_env_file()

app = FastAPI()
cors_origins = os.getenv("CORS_ORIGINS", "*")
allowed_origins = [
    origin.strip()
    for origin in (cors_origins or "").split(",")
    if origin.strip()
]
allowed_origins.extend([
    "http://localhost:5173",
    "http://127.0.0.1:5173",
])

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(dict.fromkeys(allowed_origins)),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
database_url = os.getenv("DATABASE_URL")
if not database_url:
    raise RuntimeError("DATABASE_URL environment variable is not set")

conn = psycopg2.connect(database_url)

class Student(BaseModel):
    id: int = None
    name: str = None
    course: str = None


@app.get("/students")
def get_all_students():
    with conn.cursor() as cursor:
        cursor.execute("SELECT * FROM students")
        rows = cursor.fetchall()
        result = []
        for row in rows:
            result.append({
                "id": row[0],
                "name": row[1],
                "course": row[2],
            })
    return result


@app.get("/students/{id}")
def get_single_student(id: int):
    with conn.cursor() as cursor:
        cursor.execute("SELECT * FROM students WHERE id = %s", (id,))
        row = cursor.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Student not found")
    return {"id": row[0], "name": row[1], "course": row[2]}


#create Student record
@app.post("/students", status_code=status.HTTP_201_CREATED)
def create_student(student: Student):
    try:
        if not student.name or not student.course:
            raise HTTPException(status_code=422, detail="Name and course are required")
        with conn.cursor() as cursor:
            if student.id is None:
                cursor.execute(
                    "INSERT INTO students (name, course) VALUES (%s, %s) RETURNING id",
                    (student.name, student.course),
                )
            else:
                cursor.execute(
                    "INSERT INTO students (id, name, course) VALUES (%s, %s, %s) RETURNING id",
                    (student.id, student.name, student.course),
                )
            new_id = cursor.fetchone()[0]
            conn.commit()
        return {"id": new_id, "name": student.name, "course": student.course}
    except HTTPException:
        raise
    except psycopg2.Error:
        conn.rollback()
        raise HTTPException(status_code=400, detail="ID already exists or invalid data provided")

#update student record
@app.put('/students/{id}')
def update_student_record(id : int, student : Student):
    try:
        if not student.name or not student.course:
            raise HTTPException(status_code=422, detail="Name and course are required")
        with conn.cursor() as cursor:
            cursor.execute(
                'UPDATE students SET id = COALESCE(%s, id), name = %s, course = %s WHERE id = %s',
                (student.id, student.name, student.course, id),
            )
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail='Student not found')
        conn.commit()
        return {"id": student.id or id, "name": student.name, "course": student.course}
    except HTTPException:
        raise
    except psycopg2.IntegrityError:
        conn.rollback()
        raise HTTPException(status_code=400, detail='New ID Already Exists!')
#    student record
@app.patch('/students/{id}')
def update_student_partial(id : int, student : Student):
    updates = []
    values = []
    for field in ("id", "name", "course"):
        value = getattr(student, field)
        if value is not None:
            updates.append(f"{field} = %s")
            values.append(value)
    if not updates:
        raise HTTPException(status_code=422, detail="At least one field is required")
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                f"UPDATE students SET {', '.join(updates)} WHERE id = %s",
                (*values, id),
            )
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail='Student not found')
            cursor.execute("SELECT id, name, course FROM students WHERE id = %s", (student.id or id,))
            row = cursor.fetchone()
        conn.commit()
        return {"id": row[0], "name": row[1], "course": row[2]}
    except HTTPException:
        raise
    except psycopg2.IntegrityError:
        conn.rollback()
        raise HTTPException(status_code=400, detail='New ID Already Exists!')


@app.delete('/students/{id}')
def delete_student_record(id : int):
    with conn.cursor() as cursor:
        cursor.execute('DELETE FROM students WHERE id = %s', (id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail='Student not found')
    conn.commit()
    return {"message": "Student deleted"}