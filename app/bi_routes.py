from flask import Blueprint, jsonify
import sqlite3
from datetime import datetime, timedelta
from app.config import Config
import logging

logger = logging.getLogger(__name__)
bi_blueprint = Blueprint("bi", __name__)


def get_db():
    conn = sqlite3.connect(Config.DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


@bi_blueprint.route("/metrics")
def get_metrics():
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("SELECT COUNT(*) AS total FROM issues")
        total_issues = cur.fetchone()["total"] or 0

        cur.execute("SELECT COUNT(*) AS resolved FROM issues WHERE status='Resolved'")
        resolved_issues = cur.fetchone()["resolved"] or 0

        cur.execute(
            """
            SELECT AVG(CAST((julianday('now') - julianday(report_date)) AS INTEGER)) AS avg_days
            FROM issues
            WHERE status = 'Resolved'
              AND report_date IS NOT NULL
              AND date(report_date) <= date('now')
            """
        )
        avg_time = cur.fetchone()["avg_days"] or 0

        cur.execute(
            """
            SELECT COUNT(DISTINCT tenancy_number) AS active
            FROM issues
            WHERE report_date >= date('now', '-30 days')
            """
        )
        active_users = cur.fetchone()["active"] or 0

        return jsonify(
            {
                "totalIssues": total_issues,
                "resolvedIssues": resolved_issues,
                "averageResolutionTime": round(avg_time, 1),
                "activeUsers": active_users,
            }
        )
    except Exception as e:
        logger.error(f"Error fetching metrics: {e}")
        return (
            jsonify(
                {
                    "totalIssues": 0,
                    "resolvedIssues": 0,
                    "averageResolutionTime": 0,
                    "activeUsers": 0,
                }
            ),
            500,
        )
    finally:
        conn.close()


@bi_blueprint.route("/issues-by-category")
def get_issues_by_category():
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            SELECT
                CASE
                    WHEN lower(description) LIKE '%plumb%' THEN 'Plumbing'
                    WHEN lower(description) LIKE '%electric%' THEN 'Electrical'
                    WHEN lower(description) LIKE '%wall%' OR lower(description) LIKE '%roof%' OR lower(description) LIKE '%ceiling%' THEN 'Structural'
                    WHEN lower(description) LIKE '%appliance%' OR lower(description) LIKE '%machine%' OR lower(description) LIKE '%device%' THEN 'Appliances'
                    ELSE 'Others'
                END AS category,
                COUNT(*) AS value
            FROM issues
            GROUP BY category
            ORDER BY value DESC
            """
        )
        rows = cur.fetchall()
        return jsonify([{"category": r["category"], "value": r["value"]} for r in rows])
    except Exception as e:
        logger.error(f"Error fetching categories: {e}")
        return jsonify([]), 500
    finally:
        conn.close()


@bi_blueprint.route("/issues-trend")
def get_issues_trend():
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            WITH RECURSIVE
            months(date) AS (
                SELECT date('now', 'start of month', '-5 months')
                UNION ALL
                SELECT date(date, '+1 month')
                FROM months
                WHERE date < date('now', 'start of month')
            )
            SELECT
                strftime('%Y-%m', months.date) as month,
                COALESCE(COUNT(i.id), 0) as issues,
                COALESCE(COUNT(CASE WHEN i.status = 'Resolved' THEN 1 END), 0) as resolved
            FROM months
            LEFT JOIN issues i ON strftime('%Y-%m', i.report_date) = strftime('%Y-%m', months.date)
            GROUP BY month
            ORDER BY month
            """
        )
        trend_data = [
            {"month": row["month"], "issues": row["issues"], "resolved": row["resolved"]}
            for row in cur.fetchall()
        ]

        # Ensure 6 months (fill gaps)
        if len(trend_data) < 6:
            current = datetime.now()
            existing = {t["month"]: t for t in trend_data}
            filled = []
            for i in range(5, -1, -1):
                key = (current - timedelta(days=30 * i)).strftime("%Y-%m")
                filled.append(existing.get(key, {"month": key, "issues": 0, "resolved": 0}))
            trend_data = filled

        return jsonify(trend_data)
    except Exception as e:
        logger.error(f"Error fetching trend data: {e}")
        current = datetime.now()
        fallback = []
        for i in range(5, -1, -1):
            key = (current - timedelta(days=30 * i)).strftime("%Y-%m")
            fallback.append({"month": key, "issues": 0, "resolved": 0})
        return jsonify(fallback)
    finally:
        conn.close()


@bi_blueprint.route("/resolution-times")
def get_resolution_times():
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            SELECT
                CASE
                    WHEN lower(description) LIKE '%plumb%' THEN 'Plumbing'
                    WHEN lower(description) LIKE '%electric%' THEN 'Electrical'
                    WHEN lower(description) LIKE '%wall%' OR lower(description) LIKE '%roof%' OR lower(description) LIKE '%ceiling%' THEN 'Structural'
                    WHEN lower(description) LIKE '%appliance%' OR lower(description) LIKE '%machine%' OR lower(description) LIKE '%device%' THEN 'Appliances'
                    ELSE 'Others'
                END AS category,
                COALESCE(AVG(CASE
                    WHEN report_date IS NOT NULL AND date(report_date) <= date('now')
                    THEN CAST((julianday('now') - julianday(report_date)) AS INTEGER)
                    ELSE NULL
                END), 0) AS time
            FROM issues
            WHERE status = 'Resolved'
            GROUP BY category
            ORDER BY time DESC
            """
        )
        rows = cur.fetchall()
        return jsonify(
            [{"category": row["category"], "time": round(row["time"], 1)} for row in rows]
        )
    except Exception as e:
        logger.error(f"Error fetching resolution times: {e}")
        return jsonify([])
    finally:
        conn.close()
