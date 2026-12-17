from flask import Blueprint, render_template, request, jsonify, redirect, url_for, send_from_directory, session
from flask_login import login_required, login_user, logout_user
from app.database import (
    validate_tenancy,
    register_tenant,
    report_issue,
    get_all_issues,
    get_all_reports,
    update_issue_status,
    schedule_maintenance_visit,
)
from app.chatbot import Chatbot
from app.config import Config
import os
import sqlite3
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

main_blueprint = Blueprint("main", __name__)


@main_blueprint.route("/")
def home():
    return render_template("index.html")


@main_blueprint.route("/login", methods=["GET", "POST"])
def login():
    from app import User  # reuse demo user class

    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        if username == "admin" and password == "adminpass":
            user = User("1", username, password)
            login_user(user)
            return redirect(url_for("main.admin"))
        return "Invalid credentials", 401
    return render_template("login.html")


@main_blueprint.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("main.login"))


@main_blueprint.route("/admin")
@login_required
def admin():
    return render_template("admin.html")


@main_blueprint.route("/uploads/<filename>")
def uploaded_file(filename):
    try:
        return send_from_directory(Config.UPLOAD_FOLDER, filename)
    except Exception:
        return "File not found", 404


@main_blueprint.route("/api/initial_options", methods=["GET"])
def initial_options():
    options = [
        {"text": "Pay Rent", "value": "1"},
        {"text": "Report Issue", "value": "2"},
        {"text": "View Reports", "value": "3"},
        {"text": "Ask Questions", "value": "4"},
    ]
    return jsonify({"options": options})


@main_blueprint.route("/api/validate_tenancy", methods=["POST"])
def api_validate_tenancy():
    try:
        data = request.get_json(silent=True) or {}
        tenancy_number = data.get("tenancy_number")
        exists = validate_tenancy(tenancy_number)
        message = "Tenancy number found." if exists else "This tenancy number is not in our system."
        return jsonify({"exists": exists, "message": message})
    except Exception:
        return jsonify({"error": "Failed to validate tenancy."}), 500


@main_blueprint.route("/api/register_tenant", methods=["POST"])
def api_register_tenant():
    try:
        data = request.get_json(silent=True) or {}
        success, message = register_tenant(data)
        return jsonify({"success": success, "message": message})
    except Exception:
        return jsonify({"error": "Failed to register tenant."}), 500


@main_blueprint.route("/api/report_issue", methods=["POST"])
def api_report_issue():
    try:
        data = request.get_json(silent=True) or {}
        tenancy_number = data.get("tenancy_number")
        description = data.get("description")
        images = data.get("images", [])
        if not validate_tenancy(tenancy_number):
            return jsonify({"success": False, "message": "Invalid tenancy number. Please register first."})
        success, issue_id = report_issue(tenancy_number, description, images)
        return jsonify({"success": success, "issue_id": issue_id})
    except Exception:
        return jsonify({"success": False, "message": "Error processing the issue report."}), 500


@main_blueprint.route("/api/upload_issue_image", methods=["POST"])
def upload_issue_image():
    if "photo" not in request.files:
        return jsonify({"success": False, "error": "No file part"})
    file = request.files["photo"]
    if file.filename == "":
        return jsonify({"success": False, "error": "No selected file"})
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    ext = os.path.splitext(file.filename)[1]
    filename = f"issue_temp_{timestamp}{ext}"
    file_path = os.path.join(Config.UPLOAD_FOLDER, filename)
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
    file.save(file_path)
    relative_path = f"/uploads/{filename}"
    return jsonify({"success": True, "file_path": relative_path, "filename": filename})


@main_blueprint.route("/api/schedule_visit", methods=["POST"])
@login_required
def api_schedule_visit():
    try:
        data = request.get_json(silent=True) or {}
        issue_id = data.get("issue_id")
        visit_date = data.get("visit_date")
        visit_time = data.get("visit_time")
        is_reschedule = data.get("is_reschedule", False)
        if not all([issue_id, visit_date, visit_time]):
            return jsonify({"success": False, "message": "Missing required information"})
        success = schedule_maintenance_visit(issue_id, visit_date, visit_time)
        if success:
            return jsonify({"success": True, "message": f"Visit {'rescheduled' if is_reschedule else 'scheduled'} successfully"})
        else:
            return jsonify({"success": False, "message": "Issue not found"})
    except Exception:
        return jsonify({"success": False, "message": "Server error occurred"}), 500


@main_blueprint.route("/api/update_issue_status", methods=["POST"])
@login_required
def api_update_issue_status():
    try:
        data = request.get_json(silent=True) or {}
        issue_id = data.get("issue_id")
        new_status = data.get("status")
        success, message = update_issue_status(issue_id, new_status)
        return jsonify({"success": success, "message": message})
    except Exception:
        return jsonify({"success": False, "message": "Failed to update status"}), 500


@main_blueprint.route("/api/get_all_issues", methods=["GET"])
def api_get_all_issues():
    try:
        issues = get_all_issues()
        return jsonify({"success": True, "issues": issues})
    except Exception:
        return jsonify({"success": False, "message": "Error fetching issues."}), 500


@main_blueprint.route("/api/get_issue_images", methods=["GET"])
def get_issue_images():
    try:
        issue_id = request.args.get("issue_id")
        conn = sqlite3.connect(Config.DB_NAME)
        c = conn.cursor()
        c.execute("SELECT image_path FROM issue_images WHERE issue_id = ?", (issue_id,))
        images = [row[0] for row in c.fetchall()]
        conn.close()
        return jsonify({"success": True, "images": images})
    except Exception:
        return jsonify({"success": False, "images": []})


@main_blueprint.route("/api/chat", methods=["POST"])
def chat():
    try:
        data = request.get_json(silent=True) or {}
        user_message = (data.get("message") or "").strip()
        if not user_message:
            return jsonify({"error": "Empty message"}), 400

        chatbot = Chatbot()

        if "chatbot_state" in session:
            try:
                chatbot.set_state(session["chatbot_state"])
            except Exception as e:
                logger.error(f"Error restoring state: {e}")
                session.pop("chatbot_state", None)

        response_text, response_options = chatbot.get_response(user_message)

        session["chatbot_state"] = chatbot.get_state()

        return jsonify({"response": response_text, "options": response_options or []})
    except Exception as e:
        logger.error(f"Chat error: {e}")
        return jsonify({"response": "Temporary service interruption", "options": []}), 500


@main_blueprint.route("/admin/knowledge-base", methods=["GET", "POST"])
@login_required
def admin_knowledge_base():
    kb_path = os.path.join(Config.BASE_DIR, "knowledge_base.txt")

    if request.method == "POST":
        try:
            new_content = request.form.get("content", "")
            with open(kb_path, "w", encoding="utf-8") as f:
                f.write(new_content)
            return jsonify({"success": True, "message": "Knowledge base updated"})
        except Exception as e:
            return jsonify({"success": False, "message": f"Error saving: {e}"}), 500

    try:
        content = ""
        if os.path.exists(kb_path):
            with open(kb_path, "r", encoding="utf-8") as f:
                content = f.read()
        return render_template("admin_knowledge_base.html", content=content)
    except Exception as e:
        return render_template("admin_knowledge_base.html", error=str(e))


@main_blueprint.route("/api/submit_rating", methods=["POST"])
def submit_rating():
    try:
        data = request.get_json(silent=True) or {}
        message = data.get("message", "")
        rating = data.get("rating")
        timestamp = data.get("timestamp")

        ratings_dir = os.path.join(Config.BASE_DIR, "data")
        os.makedirs(ratings_dir, exist_ok=True)
        ratings_file = os.path.join(ratings_dir, "user_ratings.csv")

        if not os.path.exists(ratings_file):
            with open(ratings_file, "w", encoding="utf-8") as f:
                f.write("timestamp,rating,message\n")

        safe_message = message.replace(",", " ").replace("\n", " ").replace("\r", "")
        with open(ratings_file, "a", encoding="utf-8") as f:
            f.write(f'{timestamp},{rating},"{safe_message}"\n')

        return jsonify({"success": True})
    except Exception as e:
        print(f"Error saving rating: {e}")
        return jsonify({"success": False, "error": str(e)}), 500
