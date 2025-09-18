from dotenv import load_dotenv
load_dotenv()
from interface.web_app import create_app
from flask import redirect

app = create_app()

# Route root (/) to landing page (/welcome)
@app.route("/")
def root():
    return redirect("/welcome")

if __name__ == "__main__":
    app.run(debug=True)
