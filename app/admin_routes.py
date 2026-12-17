from flask import Blueprint, render_template, jsonify, request
from flask_login import login_required
import os
import logging
from app.config import Config

admin_blueprint = Blueprint("admin", __name__)
logger = logging.getLogger(__name__)

UNANSWERED_FILE = os.path.join(Config.BASE_DIR, "data", "unanswered_questions.txt")

# Ensure path exists at import time
try:
    os.makedirs(os.path.dirname(UNANSWERED_FILE), exist_ok=True)
    if not os.path.exists(UNANSWERED_FILE):
        with open(UNANSWERED_FILE, "a", encoding="utf-8"):
            pass
except Exception as e:
    logger.error(f"Failed to create unanswered file: {e}")


@admin_blueprint.route("/api/unanswered_questions", methods=["GET"])
@login_required
def get_unanswered_questions():
    try:
        if not os.path.exists(UNANSWERED_FILE):
            return jsonify([])
        with open(UNANSWERED_FILE, "r", encoding="utf-8") as f:
            questions = [line.strip() for line in f if line.strip()]
        return jsonify(questions)
    except Exception as e:
        logger.error(f"Error getting unanswered questions: {e}")
        return jsonify({"error": "Server error"}), 500


@admin_blueprint.route("/api/unanswered_questions", methods=["DELETE"])
@login_required
def delete_unanswered_question():
    try:
        question = request.args.get("question", "")
        if not question:
            return jsonify({"success": False, "error": "Missing question"}), 400

        if not os.path.exists(UNANSWERED_FILE):
            return jsonify({"success": False, "error": "File not found"})

        with open(UNANSWERED_FILE, "r", encoding="utf-8") as f:
            questions = [line.strip() for line in f if line.strip()]

        updated = [q for q in questions if q != question]

        with open(UNANSWERED_FILE, "w", encoding="utf-8") as f:
            f.write("\n".join(updated) + ("\n" if updated else ""))

        return jsonify({"success": True})
    except Exception as e:
        logger.error(f"Error deleting question: {e}")
        return jsonify({"success": False, "error": str(e)})


@admin_blueprint.route("/api/unanswered_questions", methods=["POST"])
@login_required
def add_unanswered_question():
    try:
        data = request.get_json(silent=True) or {}
        question = data.get("question", "").strip()
        if not question:
            return jsonify({"success": False, "error": "Question is required"}), 400

        os.makedirs(os.path.dirname(UNANSWERED_FILE), exist_ok=True)
        with open(UNANSWERED_FILE, "a", encoding="utf-8") as f:
            f.write(f"{question}\n")

        return jsonify({"success": True})
    except Exception as e:
        logger.error(f"Error adding unanswered question: {e}")
        return jsonify({"success": False, "error": str(e)})


@admin_blueprint.route("/ratings")
@login_required
def view_ratings():
    try:
        ratings_file = os.path.join(Config.BASE_DIR, "data", "user_ratings.csv")
        if not os.path.exists(ratings_file):
            return render_template("admin_ratings.html", ratings=[], error="No ratings found")

        with open(ratings_file, "r", encoding="utf-8") as f:
            lines = f.readlines()

        ratings = []
        for i, line in enumerate(lines):
            if i == 0:
                continue
            parts = line.strip().split(",", 2)
            if len(parts) >= 3:
                timestamp, rating, message = parts
                ratings.append(
                    {
                        "timestamp": timestamp,
                        "rating": int(rating),
                        "message": message.strip('"'),
                    }
                )
        ratings.sort(key=lambda x: x["timestamp"], reverse=True)
        return render_template("admin_ratings.html", ratings=ratings)
    except Exception as e:
        return render_template("admin_ratings.html", ratings=[], error=str(e))
