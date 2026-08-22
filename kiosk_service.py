from flask import Flask, request, jsonify
import redis
import sqlite3
import uuid
import json
from datetime import datetime

app = Flask(__name__)
r = redis.Redis(host='localhost', port=6379, decode_responses=True)

def init_db():
    conn = sqlite3.connect("attendees.db")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS attendees (
            attendee_id TEXT PRIMARY KEY,
            name TEXT,
            status TEXT,
            job_id TEXT,
            last_updated TEXT
        )
    """)
    conn.commit()
    conn.close()

@app.route('/checkin', methods=['POST'])
def checkin():
    data = request.get_json()
    attendee_id = data.get("attendee_id")
    name = data.get("name")

    conn = sqlite3.connect("attendees.db")
    row = conn.execute(
        "SELECT status FROM attendees WHERE attendee_id = ?", (attendee_id,)
    ).fetchone()

    if row is not None and row[0] in ("PENDING", "CHECKED_IN"):
        conn.close()
        return jsonify({
            "attendee_id": attendee_id,
            "status": row[0],
            "message": "Already checked in. No duplicate print job created."
        }), 200

    
    job_id = str(uuid.uuid4())
    now = datetime.now().isoformat()

    conn.execute("""
        INSERT INTO attendees (attendee_id, name, status, job_id, last_updated)
        VALUES (?, ?, 'PENDING', ?, ?)
        ON CONFLICT(attendee_id) DO UPDATE SET status='PENDING', job_id=excluded.job_id, last_updated=excluded.last_updated
    """, (attendee_id, name, job_id, now))
    conn.commit()
    conn.close()

    
    job_payload = json.dumps({
        "job_id": job_id,
        "attendee_id": attendee_id,
        "name": name
    })
    r.lpush("print_jobs", job_payload)

    return jsonify({
        "attendee_id": attendee_id,
        "status": "PENDING",
        "message": "Badge print job submitted. Waiting for printer confirmation."
    }), 202
#using the webhook to receive print job completion notifications from the printer vendor(where out-of-order happens)
@app.route('/webhook/print-complete', methods=['POST'])
def print_complete():
    data = request.get_json()
    job_id = data.get("job_id")
    attendee_id = data.get("attendee_id")
    success = data.get("success")

    conn = sqlite3.connect("attendees.db")
    row = conn.execute(
        "SELECT job_id, status FROM attendees WHERE attendee_id = ?", (attendee_id,)
    ).fetchone()

    if row is None:
        conn.close()
        return jsonify({"error": "unknown attendee"}), 404

    current_job_id, current_status = row

    # Only accept this confirmation if it matches the CURRENT job for this attendee
    # (protects against stale/out-of-order confirmations for an old job)
    if current_job_id != job_id:
        conn.close()
        return jsonify({"message": "Stale job confirmation ignored"}), 200

    if current_status == "CHECKED_IN":
        conn.close()
        return jsonify({"message": "Already checked in, ignoring duplicate confirmation"}), 200

    new_status = "CHECKED_IN" if success else "PRINT_FAILED"
    conn.execute(
        "UPDATE attendees SET status = ?, last_updated = ? WHERE attendee_id = ?",
        (new_status, datetime.now().isoformat(), attendee_id)
    )
    conn.commit()
    conn.close()

    return jsonify({"attendee_id": attendee_id, "status": new_status}), 200

@app.route('/status/<attendee_id>', methods=['GET'])
def get_status(attendee_id):
    conn = sqlite3.connect("attendees.db")
    row = conn.execute(
        "SELECT attendee_id, name, status, last_updated FROM attendees WHERE attendee_id = ?",
        (attendee_id,)
    ).fetchone()
    conn.close()
    if row is None:
        return jsonify({"error": "attendee not found"}), 404
    return jsonify({
        "attendee_id": row[0], "name": row[1], "status": row[2], "last_updated": row[3]
    })

if __name__ == '__main__':
    init_db()
    app.run(port=5002, debug=True, use_reloader=False)