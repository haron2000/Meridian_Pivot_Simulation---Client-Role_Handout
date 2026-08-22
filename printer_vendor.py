import redis
import json
import time
import random
import requests
import threading

r = redis.Redis(host='localhost', port=6379, decode_responses=True)

KIOSK_WEBHOOK_URL = "http://127.0.0.1:5002/webhook/print-complete"

def process_job(job_payload):
    job = json.loads(job_payload)
    job_id = job["job_id"]
    attendee_id = job["attendee_id"]
    name = job["name"]

    print(f"[Printer] Received job {job_id} for {name}. Printing...", flush=True)

    # Simulate real printing taking some time (2-8 seconds)
    print_time = random.uniform(2, 8)
    time.sleep(print_time)

    
    success = random.random() > 0.1

    print(f"[Printer] Job {job_id} for {name} finished. Success={success}", flush=True)

    # Call back the kiosk's webhook with the result
    try:
        requests.post(KIOSK_WEBHOOK_URL, json={
            "job_id": job_id,
            "attendee_id": attendee_id,
            "success": success
        }, timeout=5)
    except requests.exceptions.RequestException as e:
        print(f"[Printer] Failed to call kiosk webhook: {e}", flush=True)

def listen_for_jobs():
    print("[Printer] Vendor worker started, waiting for print jobs...", flush=True)
    while True:
        # BRPOP blocks until a job appears, then pops it off the queue
        _, job_payload = r.brpop("print_jobs")
        # Handle each job on its own thread so multiple prints can be "in flight" at once,
        # which is what lets confirmations potentially arrive out of order
        threading.Thread(target=process_job, args=(job_payload,), daemon=True).start()

if __name__ == '__main__':
    listen_for_jobs()