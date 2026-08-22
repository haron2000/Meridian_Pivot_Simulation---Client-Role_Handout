import requests
import time

KIOSK_URL = "http://127.0.0.1:5002"

attendees = [
    {"attendee_id": "A003", "name": "Haron Mwilu"},
    {"attendee_id": "A001", "name": "Alice Wanjiru"},
    {"attendee_id": "A002", "name": "Brian Otieno"},
    {"attendee_id": "A001", "name": "Alice Wanjiru"},  # duplicate
]

for attendee in attendees:
    response = requests.post(f"{KIOSK_URL}/checkin", json=attendee)
    print(f"Scan {attendee['attendee_id']} ({attendee['name']}): {response.status_code} -> {response.json()}")
    time.sleep(1)

print("\nWaiting for print jobs to complete (up to ~10 seconds)...")
time.sleep(10)

print("\nFinal statuses:")
for attendee_id in ["A001", "A002"]:
    response = requests.get(f"{KIOSK_URL}/status/{attendee_id}")
    print(f"{attendee_id}: {response.json()}")