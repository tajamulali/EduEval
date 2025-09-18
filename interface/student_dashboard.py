from flask import Blueprint, render_template, session, redirect, url_for, request, flash
import os
import json
from datetime import datetime
from werkzeug.utils import secure_filename
from PyPDF2 import PdfReader
import docx
from database.db_connector import get_connection
from utils.file_utils import extract_text_from_file

student_bp = Blueprint("student", __name__)

UPLOAD_FOLDER = "static/uploads"

@student_bp.route("/dashboard")
def dashboard():
    if "user_id" not in session or "semester" not in session:
        return redirect(url_for("auth.login"))

    user_id = session["user_id"]
    semester = session["semester"]

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    # Get all topics for student's semester
    cursor.execute("""
        SELECT t.*, teachers.name AS teacher_name
        FROM topics t
        JOIN teachers ON t.posted_by = teachers.id
        WHERE t.semester = %s
        ORDER BY t.posted_at DESC
    """, (semester,))
    topics = cursor.fetchall()



    # Check last seen topic for notification
    cursor.execute("SELECT last_seen_topic FROM users WHERE id = %s", (user_id,))
    user_data = cursor.fetchone()
    last_seen = user_data["last_seen_topic"] if user_data else None

    has_new_topic = False
    if topics:
        latest_posted = topics[0]["posted_at"]
        if last_seen is not None and latest_posted > last_seen:
            has_new_topic = True
        elif last_seen is None:
            has_new_topic = True

    # Fetch grades/results
    cursor.execute("""
        SELECT g.*, t.title AS topic_title, teachers.name AS teacher_name
        FROM grades g
        JOIN assignments a ON g.assignment_id = a.id
        JOIN topics t ON a.topic_id = t.id
        JOIN teachers ON t.posted_by = teachers.id
        WHERE a.student_id = %s
        ORDER BY g.graded_at DESC
    """, (user_id,))
    grades = cursor.fetchall()

    for g in grades:
        try:
            g["rubric_dict"] = json.loads(g.get("rubric_scores", "{}"))
            g["rubric_explanations"] = json.loads(g.get("rubric_explanations", "{}"))
            g["source_matches"] = json.loads(g.get("source_matches", "[]"))
            g["internet_sources"] = json.loads(g.get("internet_sources", "[]"))
        except Exception:
            g["rubric_dict"] = {}
            g["rubric_explanations"] = {}
            g["source_matches"] = []
            g["internet_sources"] = []

    # Fetch student profile
    cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
    user = cursor.fetchone()

    cursor.close()
    conn.close()

    # Update last_seen_topic if new topic are present
    if topics and has_new_topic:
        latest_posted = topics[0]["posted_at"]
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET last_seen_topic = %s WHERE id = %s", (latest_posted, user_id))
        conn.commit()
        cursor.close()
        conn.close()

    return render_template("student_dashboard.html",
                            topics=topics,
                            grades=grades,
                            user=user,
                            has_new_topic=has_new_topic,
                            current_time=datetime.now())




@student_bp.route("/upload", methods=["POST"])
def upload():
    if "user_id" not in session or "semester" not in session:
        return redirect(url_for("auth.login"))

    file = request.files.get("assignment")
    if not file or file.filename == "":
        flash("No file uploaded.", "danger")
        return redirect(url_for("student.dashboard"))

    filename = f"{session['user_id']}_{int(datetime.now().timestamp())}_{secure_filename(file.filename)}"
    save_path = os.path.join(UPLOAD_FOLDER, filename)
    file.save(save_path)

    # Use shared utility function
    extracted_text = ""
    try:
        extracted_text = extract_text_from_file(save_path)
    except Exception as e:
        flash(f"⚠️ Failed to extract text: {e}", "warning")

    topic_id = request.form.get("topic_id")
    teacher_id = request.form.get("teacher_id")

    if not topic_id or not teacher_id:
        flash("Missing topic or teacher info.", "danger")
        return redirect(url_for("student.dashboard"))

    conn = get_connection()
    cursor = conn.cursor()

    # Store both file path and extracted text
    cursor.execute("""
        INSERT INTO assignments (student_id, topic_id, teacher_id, file_path, extracted_text)
        VALUES (%s, %s, %s, %s, %s)
    """, (session["user_id"], topic_id, teacher_id, save_path, extracted_text))
    conn.commit()

    # Update last_seen_topic_id
    cursor.execute("UPDATE users SET last_seen_topic_id = %s WHERE id = %s", (topic_id, session["user_id"]))
    conn.commit()

    cursor.close()
    conn.close()

    flash("Assignment uploaded successfully!", "success")
    return redirect(url_for("student.dashboard"))