from flask import Blueprint, render_template, session, redirect, url_for, request, flash
from database.db_connector import get_connection
import os
import json
import io
import csv
from flask import make_response
from datetime import datetime
from grading_system.assignment_grader import AssignmentGrader
from grading_system.grading_result import GradingResult
from utils.file_utils import extract_text_from_file

teacher_bp = Blueprint("teacher", __name__)

@teacher_bp.route("/dashboard")
def dashboard():
    if not session.get("is_teacher"):
        return redirect(url_for("auth.teacher_login"))

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    teacher_id = session["user_id"]

    # Fetch the logged-in teacher's full info (name, email, profile_pic, etc.)
    cursor.execute("SELECT * FROM teachers WHERE id = %s", (teacher_id,))
    teacher = cursor.fetchone()

    # Get the latest topic posted by this teacher
    cursor.execute("""
        SELECT * FROM topics
        WHERE posted_by = %s
        ORDER BY posted_at DESC
        LIMIT 1
    """, (teacher_id,))
    topic = cursor.fetchone()

    # Fetch all assignments submitted to this teacher with grade info
    cursor.execute("""
        SELECT a.id AS assignment_id,
               a.file_path,
               a.submitted_at,
               u.name AS student_name,
               u.id AS student_id,
               u.roll_no,
               u.semester,
               t.title AS topic_title,
               g.final_score,
               g.feedback,
               g.plagiarism_score,
               g.source_matches,
               g.internet_sources,
               g.rubric_scores,
               g.rubric_explanations,
               a.seen_by_teacher
        FROM assignments a
        JOIN users u ON a.student_id = u.id
        JOIN topics t ON a.topic_id = t.id
        LEFT JOIN grades g ON g.assignment_id = a.id
        WHERE a.teacher_id = %s
        ORDER BY a.submitted_at DESC
    """, (teacher_id,))
    
    submissions = cursor.fetchall()

    # Count new/unseen submissions
    new_submissions = sum(1 for s in submissions if not s.get("seen_by_teacher"))

    # Parse JSON fields safely
    for s in submissions:
        try:
            s["source_matches"] = json.loads(s["source_matches"]) if s.get("source_matches") else []
        except:
            s["source_matches"] = []

        try:
            s["internet_sources"] = json.loads(s["internet_sources"]) if s.get("internet_sources") else []
        except:
            s["internet_sources"] = []

        try:
            s["rubric_dict"] = json.loads(s["rubric_scores"]) if s.get("rubric_scores") else {}
        except:
            s["rubric_dict"] = {}

        try:
            s["rubric_explanations"] = json.loads(s["rubric_explanations"]) if s.get("rubric_explanations") else {}
        except:
            s["rubric_explanations"] = {}

    # Mark unseen submissions as seen
    cursor.execute("""
        UPDATE assignments
        SET seen_by_teacher = TRUE
        WHERE teacher_id = %s AND seen_by_teacher = FALSE
    """, (teacher_id,))

    cursor.execute("""
        SELECT * FROM topics
        WHERE posted_by = %s
        ORDER BY posted_at DESC
    """, (teacher_id,))
    all_topics = cursor.fetchall()
    conn.commit()
    cursor.close()
    conn.close()

    # Return full teacher info and new submission count to the template
    return render_template("teacher_dashboard.html",
                       submissions=submissions,
                       topic=topic,
                       teacher=teacher,
                       new_submissions=new_submissions,
                       all_topics=all_topics)




@teacher_bp.route("/post_topic", methods=["POST"])
def post_topic():
    if not session.get("is_teacher"):
        return redirect(url_for("auth.teacher_login"))

    title = request.form["title"]
    description = request.form["description"]
    semester = request.form["semester"]
    deadline_str = request.form.get("deadline")
    deadline = datetime.strptime(deadline_str, "%Y-%m-%dT%H:%M") if deadline_str else None

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO topics (title, description, semester, posted_by, deadline)
        VALUES (%s, %s, %s, %s, %s)
    """, (title, description, semester, session["user_id"], deadline))
    conn.commit()
    cursor.close()
    conn.close()

    flash("Topic posted for Semester " + semester, "success")
    return redirect(url_for("teacher.dashboard"))



@teacher_bp.route("/grade/<int:assignment_id>")
def grade_one(assignment_id):
    if not session.get("is_teacher"):
        return redirect(url_for("auth.teacher_login"))

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    # Get assignment and topic info + extracted text
    cursor.execute("""
        SELECT a.*, t.title AS topic_title, t.id AS topic_id
        FROM assignments a
        JOIN topics t ON a.topic_id = t.id
        WHERE a.id = %s AND a.teacher_id = %s
    """, (assignment_id, session["user_id"]))
    row = cursor.fetchone()

    if not row:
        flash("Assignment not found.", "danger")
        return redirect(url_for("teacher.dashboard"))

    # Use pre-extracted text if available
    student_answer = row.get("extracted_text")
    if not student_answer:  
        student_answer = extract_text_from_file(row["file_path"])  # fallback

    # Load ideal answer (still .txt for now)
    ideal_path = os.path.join("ideal_answers", f"topic_{row['topic_id']}.txt")
    ideal = None
    if os.path.exists(ideal_path):
        ideal = extract_text_from_file(ideal_path)

    # Collect all student answers for plagiarism (use DB extracted_text if available)
    cursor.execute("""
        SELECT a.student_id, a.extracted_text, a.file_path
        FROM assignments a
        WHERE a.topic_id = %s
    """, (row["topic_id"],))
    others = cursor.fetchall()

    all_answers = {}
    for sub in others:
        ans_text = sub.get("extracted_text")
        if not ans_text:  # fallback if text missing
            ans_text = extract_text_from_file(sub["file_path"])
        all_answers[str(sub["student_id"])] = ans_text

    # Grade this assignment
    grader = AssignmentGrader()
    result = grader.grade_one(
        student_id=str(row["student_id"]),
        assignment_id=str(row["id"]),
        answer=student_answer,
        ideal_answer=ideal,
        all_answers=all_answers,
        topic_title=row["topic_title"]
    )

    # Save to DB
    cursor.execute("""
        INSERT INTO grades (assignment_id, teacher_id, rubric_scores, rubric_explanations, final_score, feedback, plagiarism_score, source_matches, internet_sources)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
        rubric_scores = VALUES(rubric_scores),
        rubric_explanations = VALUES(rubric_explanations),
        final_score = VALUES(final_score),
        feedback = VALUES(feedback),
        plagiarism_score = VALUES(plagiarism_score),
        source_matches = VALUES(source_matches),
        internet_sources = VALUES(internet_sources)
    """, (
        assignment_id,
        session["user_id"],
        json.dumps(result.rubric_scores),
        json.dumps(result.rubric_explanations),
        result.final_grade,
        result.feedback,
        result.plagiarism_score,
        json.dumps(result.source_matches),
        json.dumps(result.internet_sources)
    ))

    conn.commit()
    cursor.close()
    conn.close()

    flash("Assignment graded successfully.", "success")
    return redirect(url_for("teacher.dashboard"))


@teacher_bp.route("/grade_all")
def grade_all():
    if not session.get("is_teacher"):
        return redirect(url_for("auth.teacher_login"))

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    # Fetch all ungraded assignments for this teacher (include extracted_text)
    cursor.execute("""
        SELECT a.id AS assignment_id,
               a.student_id,
               a.file_path,
               a.extracted_text,
               a.topic_id,
               t.title AS topic_title
        FROM assignments a
        JOIN topics t ON a.topic_id = t.id
        LEFT JOIN grades g ON g.assignment_id = a.id
        WHERE a.teacher_id = %s AND g.id IS NULL
    """, (session["user_id"],))
    assignments = cursor.fetchall()

    if not assignments:
        flash("No ungraded assignments found.", "info")
        return redirect(url_for("teacher.dashboard"))

    from grading_system.assignment_grader import AssignmentGrader
    grader = AssignmentGrader()

    topic_answers = {}   # topic_id: {assignment_id: text}
    topic_titles = {}    # topic_id: topic_title
    ideal_answers = {}   # topic_id: ideal_answer

    # Organize answers per topic
    for row in assignments:
        tid = str(row["topic_id"])
        topic_titles[tid] = row["topic_title"]
        topic_answers.setdefault(tid, {})

        # Prefer DB text, fallback to file if missing
        text = row.get("extracted_text") or ""
        if not text.strip():
            text = extract_text_from_file(row["file_path"]) 

        if text.strip():
            topic_answers[tid][str(row["assignment_id"])] = text

    # Load ideal answers
    for tid in topic_answers:
        path = os.path.join("ideal_answers", f"topic_{tid}.txt")
        ideal_answers[tid] = extract_text_from_file(path) if os.path.exists(path) else None

    # Grade all grouped by topic
    for tid, answers in topic_answers.items():
        ideal = ideal_answers.get(tid)
        topic_title = topic_titles.get(tid, "")

        for aid, ans in answers.items():
            try:
                result = grader.grade_one(
                    student_id=aid.split("_")[0],
                    assignment_id=aid,
                    answer=ans,
                    ideal_answer=ideal,
                    all_answers=answers,
                    topic_title=topic_title
                )

                cursor.execute("""
                    INSERT INTO grades (assignment_id, teacher_id, rubric_scores, rubric_explanations, final_score, feedback, plagiarism_score, source_matches, internet_sources)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                    rubric_scores = VALUES(rubric_scores),
                    rubric_explanations = VALUES(rubric_explanations),
                    final_score = VALUES(final_score),
                    feedback = VALUES(feedback),
                    plagiarism_score = VALUES(plagiarism_score),
                    source_matches = VALUES(source_matches),
                    internet_sources = VALUES(internet_sources)
                """, (
                    aid,
                    session["user_id"],
                    json.dumps(result.rubric_scores),
                    json.dumps(result.rubric_explanations),
                    result.final_grade,
                    result.feedback,
                    result.plagiarism_score,
                    json.dumps(result.source_matches),
                    json.dumps(result.internet_sources)
                ))

            except Exception as e:
                print(f"Failed grading for assignment {aid}: {e}")
                continue

    conn.commit()
    cursor.close()
    conn.close()

    flash("All assignments graded successfully.", "success")
    return redirect(url_for("teacher.dashboard"))


@teacher_bp.route("/upload_ideal", methods=["POST"])
def upload_ideal():
    if not session.get("is_teacher"):
        return redirect(url_for("auth.teacher_login"))

    file = request.files.get("ideal")
    if file and file.filename.endswith(".txt"):
        save_path = os.path.join("data", "ideal_answer.txt")
        file.save(save_path)
        flash("Ideal answer uploaded successfully.", "success")
    else:
        flash("Please upload a .txt file only.", "danger")

    return redirect(url_for("teacher.dashboard"))


@teacher_bp.route("/edit-topic/<int:topic_id>", methods=["POST"])
def edit_topic(topic_id):
    title = request.form["title"]
    description = request.form["description"]
    deadline = request.form["deadline"]

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE topics 
        SET title = %s, description = %s, deadline = %s
        WHERE id = %s AND posted_by = %s
    """, (title, description, deadline, topic_id, session["user_id"]))
    conn.commit()
    cursor.close()
    conn.close()

    flash("Topic updated successfully.", "success")
    return redirect(url_for("teacher.dashboard"))


@teacher_bp.route("/student_history/<int:student_id>")
def student_history(student_id):
    if not session.get("is_teacher"):
        return redirect(url_for("auth.teacher_login"))
    
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT g.*, a.file_path, u.name AS student_name
        FROM grades g
        JOIN assignments a ON g.assignment_id = a.id
        JOIN users u ON a.student_id = u.id
        WHERE u.id = %s
        ORDER BY g.graded_at DESC
    """, (student_id,))
    records = cursor.fetchall()

    # Parse rubric_scores JSON safely before rendering
    import json
    for r in records:
        try:
            r["rubric_dict"] = json.loads(r["rubric_scores"]) if r.get("rubric_scores") else {}
        except Exception:
            r["rubric_dict"] = {}

    cursor.close()
    conn.close()

    return render_template("student_history.html", records=records)

@teacher_bp.route("/delete-topic/<int:topic_id>", methods=["POST"])
def delete_topic(topic_id):
    if not session.get("is_teacher"):
        return redirect(url_for("auth.teacher_login"))

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM topics WHERE id = %s AND posted_by = %s", (topic_id, session["user_id"]))
    conn.commit()
    cursor.close()
    conn.close()

    flash("Topic deleted.", "info")
    return redirect(url_for("teacher.dashboard"))

@teacher_bp.route("/grade-summary")
def grade_summary():
    if not session.get("is_teacher"):
        return redirect(url_for("auth.teacher_login"))

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    # Fetch all semesters for dropdown
    cursor.execute("""
        SELECT DISTINCT u.semester
        FROM users u
        JOIN assignments a ON u.id = a.student_id
        WHERE a.teacher_id = %s
    """, (session["user_id"],))
    semesters = [row["semester"] for row in cursor.fetchall()]

    # Handle semester filter
    selected_semester = request.args.get("semester")

    base_query = """
        SELECT u.name AS student_name,
               u.roll_no,
               u.semester,
               g.final_score,
               g.plagiarism_score,
               g.source_matches,
               g.internet_sources,
               a.submitted_at
        FROM grades g
        JOIN assignments a ON g.assignment_id = a.id
        JOIN users u ON a.student_id = u.id
        WHERE a.teacher_id = %s
    """
    params = [session["user_id"]]

    if selected_semester:
        base_query += " AND u.semester = %s"
        params.append(selected_semester)

    base_query += " ORDER BY u.semester, g.plagiarism_score DESC"

    cursor.execute(base_query, params)
    rows = cursor.fetchall()

    # Parse JSON fields
    for r in rows:
        try:
            r["source_matches"] = json.loads(r["source_matches"]) if r.get("source_matches") else []
        except:
            r["source_matches"] = []

        try:
            r["internet_sources"] = json.loads(r["internet_sources"]) if r.get("internet_sources") else []
        except:
            r["internet_sources"] = []

    cursor.close()
    conn.close()

    return render_template("grade_summary.html",
                           rows=rows,
                           semesters=semesters,
                           selected_semester=selected_semester)

from flask import request

@teacher_bp.route("/grade-summary/export")
def export_csv():
    if not session.get("is_teacher"):
        return redirect(url_for("auth.teacher_login"))

    semester = request.args.get("semester")  # 🌟 Optional semester filter

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    base_query = """
        SELECT u.name AS student_name,
               u.roll_no,
               u.semester,
               g.final_score,
               g.plagiarism_score,
               g.source_matches,
               g.internet_sources,
               a.submitted_at
        FROM grades g
        JOIN assignments a ON g.assignment_id = a.id
        JOIN users u ON a.student_id = u.id
        WHERE a.teacher_id = %s
    """

    params = [session["user_id"]]

    if semester:
        base_query += " AND u.semester = %s"
        params.append(semester)

    base_query += " ORDER BY u.semester, g.plagiarism_score DESC"
    cursor.execute(base_query, params)

    rows = cursor.fetchall()
    cursor.close()
    conn.close()

    # Generate CSV
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Name", "Roll No", "Semester", "Final Grade", "Plagiarism %", "Matched Students", "Internet Sources", "Submitted At"])

    for row in rows:
        matches = ", ".join(str(item) for item in json.loads(row["source_matches"] or "[]"))
        sources = ", ".join(str(item) for item in json.loads(row["internet_sources"] or "[]"))

        writer.writerow([
            row["student_name"],
            row["roll_no"],
            row["semester"],
            row['final_score'],
            row["plagiarism_score"],
            matches,
            sources,
            row["submitted_at"]
        ])

    response = make_response(output.getvalue())
    filename = f"grade_summary_{semester or 'all'}.csv"
    response.headers["Content-Disposition"] = f"attachment; filename={filename}"
    response.headers["Content-type"] = "text/csv"
    return response
