import os
from flask import Flask
from interface.auth import auth_bp
from interface.student_dashboard import student_bp
from interface.teacher_dashboard import teacher_bp
from interface.profile import profile_bp

def create_app():
    app = Flask(__name__, template_folder=os.path.abspath("templates"),static_folder=os.path.abspath("static"))

    app.secret_key = "edueval"

    # Register blueprints
    app.register_blueprint(auth_bp, url_prefix="/")
    app.register_blueprint(student_bp, url_prefix="/student")
    app.register_blueprint(teacher_bp, url_prefix="/teacher")
    app.register_blueprint(profile_bp)


    return app

