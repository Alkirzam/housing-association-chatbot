import os
import sqlite3
from datetime import datetime
from app.config import Config

DB_NAME = Config.DB_NAME


def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with sqlite3.connect(DB_NAME) as conn:
        c = conn.cursor()

        # Tenants
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS tenants (
                tenancy_number TEXT PRIMARY KEY,
                name TEXT,
                address TEXT,
                postcode TEXT,
                phone TEXT,
                email TEXT
            )
            """
        )

        # Issues
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS issues (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tenancy_number TEXT,
                description TEXT,
                status TEXT DEFAULT 'New',
                report_date TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (tenancy_number) REFERENCES tenants(tenancy_number)
            )
            """
        )

        # Issue images
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS issue_images (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                issue_id INTEGER,
                image_path TEXT,
                FOREIGN KEY (issue_id) REFERENCES issues(id)
            )
            """
        )

        # Maintenance visits
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS maintenance_visits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                issue_id INTEGER,
                visit_date TEXT,
                visit_time TEXT,
                status TEXT DEFAULT 'Scheduled',
                FOREIGN KEY (issue_id) REFERENCES issues(id)
            )
            """
        )

        conn.commit()


def validate_tenancy(tenancy_number):
    with sqlite3.connect(DB_NAME) as conn:
        c = conn.cursor()
        c.execute(
            "SELECT 1 FROM tenants WHERE tenancy_number = ?",
            (tenancy_number,),
        )
        return c.fetchone() is not None


def register_tenant(data):
    with sqlite3.connect(DB_NAME) as conn:
        c = conn.cursor()
        try:
            c.execute(
                "SELECT tenancy_number FROM tenants WHERE tenancy_number = ?",
                (data["tenancy_number"],),
            )
            if c.fetchone():
                return False, "This tenancy number is already registered"

            c.execute(
                """
                INSERT INTO tenants (tenancy_number, name, address, postcode, phone, email)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    data["tenancy_number"],
                    data["name"],
                    data["address"],
                    data["postcode"],
                    data["phone"],
                    data["email"],
                ),
            )
            conn.commit()
            return True, "Registration successful"
        except sqlite3.IntegrityError:
            return False, "Registration failed: Tenancy number already exists"
        except Exception:
            return False, "Registration failed"


def report_issue(tenancy_number, description, photo_filenames):
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()

        # Insert issue
        c.execute(
            """
            INSERT INTO issues (tenancy_number, description, status, report_date)
            VALUES (?, ?, ?, ?)
            """,
            (
                tenancy_number,
                description,
                "New",
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        issue_id = c.lastrowid

        # Handle photos
        if photo_filenames:
            photos = (
                photo_filenames.split(",")
                if isinstance(photo_filenames, str)
                else photo_filenames
            )
            photos = [p.strip() for p in photos if p and p.strip()]

            for photo_path in photos:
                filename = os.path.basename(photo_path.replace("/uploads/", ""))
                if not filename:
                    continue

                new_filename = f"issue_{issue_id}_{filename}"
                old_file = os.path.join(Config.UPLOAD_FOLDER, filename)
                new_file = os.path.join(Config.UPLOAD_FOLDER, new_filename)
                new_db_path = f"/uploads/{new_filename}"

                try:
                    if os.path.exists(old_file):
                        os.rename(old_file, new_file)
                    # Insert db row regardless, in case file was already renamed
                    c.execute(
                        "INSERT INTO issue_images (issue_id, image_path) VALUES (?, ?)",
                        (issue_id, new_db_path),
                    )
                except Exception:
                    # still try to record path entry; file may have been moved
                    c.execute(
                        "INSERT INTO issue_images (issue_id, image_path) VALUES (?, ?)",
                        (issue_id, new_db_path),
                    )

        conn.commit()
        return True, issue_id
    except Exception:
        return False, None
    finally:
        conn.close()


def get_all_issues():
    with sqlite3.connect(DB_NAME) as conn:
        c = conn.cursor()
        c.execute(
            """
            SELECT i.id, i.tenancy_number, i.description, i.status, i.report_date,
                   GROUP_CONCAT(im.image_path) as photos,
                   mv.visit_date, mv.visit_time
            FROM issues i
            LEFT JOIN issue_images im ON i.id = im.issue_id
            LEFT JOIN maintenance_visits mv ON i.id = mv.issue_id
            GROUP BY i.id
            ORDER BY i.id DESC
            """
        )
        issues = c.fetchall()

        return [
            {
                "id": row[0],
                "tenancy_number": row[1],
                "description": row[2],
                "status": row[3],
                "report_date": row[4],
                "photos": row[5] if row[5] else "No images uploaded",
                "visit_date": row[6],
                "visit_time": row[7],
            }
            for row in issues
        ]


def schedule_maintenance_visit(issue_id, visit_date, visit_time):
    with sqlite3.connect(DB_NAME) as conn:
        c = conn.cursor()
        try:
            c.execute(
                "SELECT id FROM maintenance_visits WHERE issue_id = ?",
                (issue_id,),
            )
            existing = c.fetchone()

            if existing:
                c.execute(
                    """
                    UPDATE maintenance_visits
                    SET visit_date = ?, visit_time = ?
                    WHERE issue_id = ?
                    """,
                    (visit_date, visit_time, issue_id),
                )
            else:
                c.execute(
                    """
                    INSERT INTO maintenance_visits (issue_id, visit_date, visit_time)
                    VALUES (?, ?, ?)
                    """,
                    (issue_id, visit_date, visit_time),
                )

            c.execute(
                "UPDATE issues SET status = 'Visit Scheduled' WHERE id = ?",
                (issue_id,),
            )

            conn.commit()
            return True
        except Exception:
            return False


def get_all_reports(tenancy_number):
    with sqlite3.connect(DB_NAME) as conn:
        c = conn.cursor()
        c.execute(
            """
            SELECT i.id, i.description, i.status, i.report_date,
                   mv.visit_date, mv.visit_time
            FROM issues i
            LEFT JOIN maintenance_visits mv ON i.id = mv.issue_id
            WHERE i.tenancy_number = ?
            ORDER BY i.id DESC
            """,
            (tenancy_number,),
        )
        reports = c.fetchall()

        return [
            {
                "id": row[0],
                "description": row[1],
                "status": row[2],
                "report_date": row[3],
                "visit_date": row[4],
                "visit_time": row[5],
            }
            for row in reports
        ]


def get_tenant_records(tenancy_number):
    with sqlite3.connect(DB_NAME) as conn:
        conn.row_factory = sqlite3.Row
        c = conn.cursor()

        c.execute(
            "SELECT * FROM tenants WHERE tenancy_number = ?",
            (tenancy_number,),
        )
        tenant = c.fetchone()
        if not tenant:
            return None

        c.execute(
            """
            SELECT i.id, i.description, i.status, i.report_date,
                   GROUP_CONCAT(im.image_path) as photos
            FROM issues i
            LEFT JOIN issue_images im ON i.id = im.issue_id
            WHERE i.tenancy_number = ?
            GROUP BY i.id
            ORDER BY i.report_date DESC
            """,
            (tenancy_number,),
        )
        issues = [dict(row) for row in c.fetchall()]

        return {"tenant": dict(tenant), "issues": issues}


def update_issue_status(issue_id, status):
    with sqlite3.connect(DB_NAME) as conn:
        c = conn.cursor()
        try:
            c.execute("UPDATE issues SET status = ? WHERE id = ?", (status, issue_id))
            if c.rowcount == 0:
                return False, "Issue ID not found."
            conn.commit()
            return True, "Issue status updated successfully."
        except sqlite3.Error:
            return False, "Database error."


# ----- BI helpers (used by /bi routes) -----

def get_bi_metrics():
    with sqlite3.connect(DB_NAME) as conn:
        c = conn.cursor()

        c.execute("SELECT COUNT(*) FROM issues")
        total_issues = c.fetchone()[0] or 0

        c.execute("SELECT COUNT(*) FROM issues WHERE status = 'Resolved'")
        resolved_issues = c.fetchone()[0] or 0

        c.execute(
            """
            SELECT COUNT(DISTINCT tenancy_number)
            FROM issues
            WHERE report_date >= date('now', '-30 days')
            """
        )
        active_users = c.fetchone()[0] or 0

        return {
            "totalIssues": total_issues,
            "resolvedIssues": resolved_issues,
            "averageResolutionTime": 0,
            "activeUsers": active_users,
        }


def get_bi_categories():
    with sqlite3.connect(DB_NAME) as conn:
        c = conn.cursor()
        c.execute(
            """
            SELECT
                CASE
                    WHEN lower(description) LIKE '%plumb%' THEN 'Plumbing'
                    WHEN lower(description) LIKE '%electric%' THEN 'Electrical'
                    WHEN lower(description) LIKE '%wall%' OR lower(description) LIKE '%roof%' OR lower(description) LIKE '%ceiling%' THEN 'Structural'
                    WHEN lower(description) LIKE '%appliance%' OR lower(description) LIKE '%machine%' OR lower(description) LIKE '%device%' THEN 'Appliances'
                    ELSE 'Others'
                END as category,
                COUNT(*) as value
            FROM issues
            GROUP BY category
            ORDER BY value DESC
            """
        )
        return [{"category": row[0], "value": row[1]} for row in c.fetchall()]


def get_bi_trends():
    with sqlite3.connect(DB_NAME) as conn:
        c = conn.cursor()
        c.execute(
            """
            SELECT
                strftime('%Y-%m', report_date) as month,
                COUNT(*) as issues,
                COUNT(CASE WHEN status = 'Resolved' THEN 1 END) as resolved
            FROM issues
            GROUP BY strftime('%Y-%m', report_date)
            ORDER BY month DESC
            LIMIT 6
            """
        )
        return [
            {"month": row[0], "issues": row[1], "resolved": row[2]}
            for row in c.fetchall()
        ]


def get_bi_resolution_times():
    with sqlite3.connect(DB_NAME) as conn:
        c = conn.cursor()
        c.execute(
            """
            SELECT
                CASE
                    WHEN lower(description) LIKE '%plumb%' THEN 'Plumbing'
                    WHEN lower(description) LIKE '%electric%' THEN 'Electrical'
                    WHEN lower(description) LIKE '%wall%' OR lower(description) LIKE '%roof%' OR lower(description) LIKE '%ceiling%' THEN 'Structural'
                    WHEN lower(description) LIKE '%appliance%' OR lower(description) LIKE '%machine%' OR lower(description) LIKE '%device%' THEN 'Appliances'
                    ELSE 'Others'
                END as category,
                julianday('now') - julianday(report_date) as time
            FROM issues
            WHERE status = 'Resolved'
            GROUP BY category
            """
        )
        return [
            {"category": row[0], "time": round(row[1], 1) if row[1] else 0}
            for row in c.fetchall()
        ]
