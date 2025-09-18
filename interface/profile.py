from flask import Blueprint, render_template, request, session, redirect, url_for
import os
import json
from werkzeug.utils import secure_filename
from database.db_connector import get_connection

profile_bp = Blueprint("profile", __name__)

UPLOAD_FOLDER = "static/profile_pics"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

@profile_bp.route("/profile", methods=["GET", "POST"])
def profile():
    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    user_id = session["user_id"]
    is_teacher = session.get("is_teacher", False)

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        profile_pic = request.files.get("profile_pic")

        # For students
        if not is_teacher:
            semester = request.form["semester"]
            roll_no = request.form["roll_no"]
            password = request.form.get("password")

            if profile_pic and profile_pic.filename:
                filename = secure_filename(profile_pic.filename)
                pic_path = os.path.join(UPLOAD_FOLDER, filename)
                profile_pic.save(pic_path)
                profile_pic_db = os.path.join("static/profile_pics", filename)
                cursor.execute("""
                    UPDATE users SET name=%s, email=%s, semester=%s, roll_no=%s,
                    profile_pic=%s WHERE id=%s
                """, (name, email, semester, roll_no, profile_pic_db, user_id))
            else:
                cursor.execute("""
                    UPDATE users SET name=%s, email=%s, semester=%s, roll_no=%s
                    WHERE id=%s
                """, (name, email, semester, roll_no, user_id))

            if password:
                cursor.execute("UPDATE users SET password=%s WHERE id=%s", (password, user_id))

        # For teachers
        else:
            if profile_pic and profile_pic.filename:
                filename = secure_filename(profile_pic.filename)
                pic_path = os.path.join(UPLOAD_FOLDER, filename)
                profile_pic.save(pic_path)
                profile_pic_db = os.path.join("static/profile_pics", filename)
                cursor.execute("UPDATE teachers SET name=%s, email=%s, profile_pic=%s WHERE id=%s",
                               (name, email, profile_pic_db, user_id))
            else:
                cursor.execute("UPDATE teachers SET name=%s, email=%s WHERE id=%s",
                               (name, email, user_id))

        conn.commit()

    # Fetch user data
    if is_teacher:
        cursor.execute("SELECT * FROM teachers WHERE id = %s", (user_id,))
        teacher = cursor.fetchone()
        cursor.close()
        conn.close()
        return render_template("teacher_profile.html", teacher=teacher)
    else:
        cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
        student = cursor.fetchone()
        cursor.close()
        conn.close()
        return render_template("student_profile.html", user=student)
