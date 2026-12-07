"""
Flask entry point: Engineering Data Analytics Web Application (AIP-01).

Continued from Laboratory Activity 10:
  - Flask app with instance-relative config, Flask-SQLAlchemy (SQLite) and Flask-Login
  - User registration/login with hashed passwords and Flask-WTF validated forms
  - base.html layout with shared navigation and flash messages
  - the protected "students" page pattern, now the protected research dashboard

New for the final project:
  - secret key loaded from the environment (.env), never committed
  - CSRF protection on every POST, including Sign Out
  - animated Sign Up, Sign In and Sign Out pages
  - research dashboard, dataset view and methodology page
  - Run Analysis action that executes the analysis/ pipeline
  - research outputs served only through login-protected routes

Run:  py app.py   then open http://127.0.0.1:5000/
"""
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv
from flask import (Flask, abort, flash, redirect, render_template, request, send_from_directory,
                   url_for)
from flask_login import LoginManager, current_user, login_required, login_user, logout_user
from flask_wtf.csrf import CSRFError, CSRFProtect
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from analysis import PipelineError, load_preview, load_results, run_pipeline
from analysis import config as research
from forms import LoginForm, LogoutForm, RegisterForm, RunAnalysisForm
from models import User, db

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# Step 1: Initialize Flask app with instance-relative config (as in Activity 10)
app = Flask(__name__, instance_relative_config=True)
os.makedirs(app.instance_path, exist_ok=True)

# Step 2: Configuration. The secret key comes from .env, not from source code.
secret = os.environ.get("SECRET_KEY")
if not secret:
    secret = secrets.token_hex(32)
    print("WARNING: SECRET_KEY is not set. A temporary key was generated, so all users will be "
          "signed out when the app restarts. Copy .env.example to .env and set SECRET_KEY.")
app.config["SECRET_KEY"] = secret
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URL", "sqlite:///" + os.path.join(app.instance_path, "app.db"))
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

# Step 3: Extensions
db.init_app(app)
csrf = CSRFProtect(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Please sign in to view the research dashboard."

OUTPUT_DIRS = {"static": research.OUTPUT_STATIC, "animations": research.OUTPUT_ANIMATIONS,
               "tables": research.OUTPUT_TABLES}


@login_manager.user_loader
def load_user(user_id):
    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None


@app.context_processor
def inject_globals():
    # The Sign Out form (with its CSRF token) is needed in the navigation on every page.
    return {"logout_form": LogoutForm(), "project": research}


@app.template_filter("num")
def format_number(value, digits=1):
    """Format numbers with thousands separators; show 'n/a' for missing values."""
    if value is None:
        return "n/a"
    try:
        return f"{float(value):,.{int(digits)}f}"
    except (TypeError, ValueError):
        return value


# ------------------------------------------------------------------ public pages
@app.route("/")
def home():
    return render_template("home.html")


@app.route("/about")
def about():
    return render_template("about.html", results=load_results())


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    form = RegisterForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        if User.query.filter_by(email=email).first():
            flash("An account with that email already exists. Please sign in instead.", "error")
            return render_template("register.html", form=form)
        user = User(email=email, password=generate_password_hash(form.password.data))
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError:          # two submissions at once
            db.session.rollback()
            flash("An account with that email already exists. Please sign in instead.", "error")
            return render_template("register.html", form=form)
        flash("Account created successfully. Please sign in.", "success")
        return redirect(url_for("login"))
    if request.method == "POST":
        flash("Please fix the highlighted fields and try again.", "error")
    return render_template("register.html", form=form)


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.strip().lower()).first()
        if user and check_password_hash(user.password, form.password.data):
            login_user(user)
            flash("Signed in successfully. Welcome to the research dashboard.", "success")
            next_page = request.args.get("next", "")
            # Only follow relative "next" links to avoid redirecting to other sites
            if next_page.startswith("/") and not next_page.startswith("//"):
                return redirect(next_page)
            return redirect(url_for("dashboard"))
        flash("Invalid email or password.", "error")
    return render_template("login.html", form=form)


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    form = LogoutForm()
    if not form.validate_on_submit():
        abort(400)
    logout_user()
    return redirect(url_for("signed_out"))


@app.route("/signed-out")
def signed_out():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return render_template("signed_out.html")


# ------------------------------------------------------------------ protected research views
@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", results=load_results(), run_form=RunAnalysisForm())


@app.route("/dataset")
@login_required
def dataset():
    preview = load_preview(15)
    return render_template("dataset.html", results=load_results(),
                           preview=preview.to_dict(orient="records") if preview is not None else None,
                           columns=list(preview.columns) if preview is not None else [])


@app.route("/run-analysis", methods=["POST"])
@login_required
def run_analysis():
    form = RunAnalysisForm()
    if not form.validate_on_submit():
        abort(400)
    try:
        results = run_pipeline()
    except PipelineError as exc:
        flash(f"Analysis stopped: {exc}", "error")
    except Exception as exc:  # unexpected problem: keep the app running and show a readable message
        app.logger.exception("Unexpected pipeline failure")
        flash(f"Analysis failed unexpectedly ({type(exc).__name__}). Check the terminal log for details.",
              "error")
    else:
        flash(f"Analysis complete: {results['subset']['rows']:,} rows analysed in "
              f"{results['timings_seconds']['total']:.2f} s. All graphs and animations were regenerated.",
              "success")
    return redirect(url_for("dashboard"))


@app.route("/outputs/<kind>/<path:filename>")
@login_required
def output_file(kind, filename):
    """Research files are served only to signed-in users (not from the public static folder)."""
    folder = OUTPUT_DIRS.get(kind)
    if folder is None:
        abort(404)
    download = request.args.get("download") == "1"
    return send_from_directory(folder, filename, as_attachment=download)


@app.route("/download/cleaned-data")
@login_required
def download_cleaned():
    return send_from_directory(research.PROCESSED_DIR, "cleaned_latency_data.csv", as_attachment=True)


# ------------------------------------------------------------------ friendly error pages
@app.errorhandler(CSRFError)
def handle_csrf_error(e):
    flash("Your form session expired. Please try again.", "error")
    return redirect(request.referrer or url_for("home"))


@app.errorhandler(400)
def bad_request(e):
    return render_template("error.html", code=400, message="The request could not be processed."), 400


@app.errorhandler(405)
def method_not_allowed(e):
    return render_template("error.html", code=405,
                           message="That action must be submitted with a button, not opened as a link."), 405


@app.errorhandler(404)
def not_found(e):
    return render_template("error.html", code=404,
                           message="The page or file you are looking for does not exist."), 404


@app.errorhandler(500)
def server_error(e):
    return render_template("error.html", code=500,
                           message="Something went wrong on our side. Please try again."), 500


# Create the (empty) account database the first time the app starts
with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG", "1") == "1")
