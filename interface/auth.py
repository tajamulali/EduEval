from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from database.db_connector import get_connection

auth_bp = Blueprint("auth", __name__)

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        conn = get_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["email"] = user["email"]

            if user.get("roll_no"): 
                session["semester"] = user["semester"]
                return redirect(url_for("student.dashboard"))
            else:
                return redirect(url_for("teacher.dashboard"))
        else:
            flash("Invalid email or password", "danger")
    return render_template("login.html")


@auth_bp.route("/welcome")
def welcome():
    return render_template("welcome.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]
        roll_no = request.form["roll_no"]
        semester = int(request.form["semester"])

        password_hash = generate_password_hash(password)

        conn = get_connection()
        cursor = conn.cursor()

        try:
            cursor.execute("""
                INSERT INTO users (name, email, password_hash, roll_no, semester)
                VALUES (%s, %s, %s, %s, %s)
            """, (name, email, password_hash, roll_no, semester))
            conn.commit()
            flash("Student registered. You can now log in.", "success")
            return redirect(url_for("auth.login"))
        except Exception as e:
            flash("Registration failed: " + str(e), "danger")
        finally:
            cursor.close()
            conn.close()

    return render_template("register.html")
@auth_bp.route("/teacher_login", methods=["GET", "POST"])
def teacher_login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM teachers WHERE email = %s", (email,))
        teacher = cursor.fetchone()
        cursor.close()
        conn.close()

        print(f"🔍 Found teacher: {teacher}")

        if teacher and check_password_hash(teacher["password_hash"], password):
            session.clear()
            session["user_id"] = teacher["id"]
            session["name"] = teacher["name"]
            session["is_teacher"] = True
            return redirect(url_for("teacher.dashboard"))

        else:
            print("❌ Invalid credentials")
            flash("Invalid credentials", "danger")

    return render_template("teacher_login.html")



@auth_bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.welcome"))
