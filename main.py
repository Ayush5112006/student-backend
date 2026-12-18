from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel
import psycopg2

app = FastAPI()
conn = psycopg2.connect(
    host="localhost",
    port=5433,
    database="postgres",
    user="postgres",
    password="4426"
)


class Student(BaseModel):
    id: int | None = None
    name: str
    course: str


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
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM students WHERE id = %s", (id,))
            row = cursor.fetchone()
        if row:
            return {
                "id": row[0],
                "name": row[1],
                "course": row[2],
            }
        else:
            return {"error": "Student not found"}
    except Exception:
        raise HTTPException(status_code=404, detail="ID not found")


#create Student record
@app.post("/students", status_code=status.HTTP_201_CREATED)
def create_student(student: Student):
    try:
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
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=400, detail="ID already exists or invalid data provided")

#update student record
@app.put("/students/{id}")
def update_student(id: int, student: Student):
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "UPDATE students SET name = %s, course = %s WHERE id = %s",
                (student.name, student.course, id),
            )
            if cursor.rowcount == 0:
                conn.rollback()
                raise HTTPException(status_code=404, detail="Student not found")
            conn.commit()
        return {"id": id, "name": student.name, "course": student.course}
    except psycopg2.IntegrityError:
        conn.rollback()
        raise HTTPException(status_code=400, detail="new ID already exists or invalid data provided")