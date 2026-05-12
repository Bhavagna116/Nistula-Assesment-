import urllib.request
import json

BASE = "http://localhost:8000"

SCENARIOS = [
    {
        "label": "1. MULTILINGUAL & UPSELL (Spanish guest asking about airport transfer)",
        "payload": {
            "source": "whatsapp",
            "guest_name": "Carlos Ruiz",
            "message": "Hola, ¿ofrecen servicio de traslado desde el aeropuerto? Mi vuelo llega a las 11 PM.",
            "timestamp": "2026-05-15T23:00:00Z",
            "booking_ref": "NIS-2024-1100",
            "property_id": "villa-b1"
        }
    },
    {
        "label": "2. PERSONALIZED SERVICE (Dietary requirements)",
        "payload": {
            "source": "airbnb",
            "guest_name": "Emma Watson",
            "message": "We are very excited for our trip next week! Do you offer vegan options if we book the private chef?",
            "timestamp": "2026-05-16T10:00:00Z",
            "booking_ref": "NIS-2024-1101",
            "property_id": "villa-b1"
        }
    },
    {
        "label": "3. URGENT SAFETY PROTOCOL (Angry guest, room issue)",
        "payload": {
            "source": "booking_com",
            "guest_name": "Mark Johnson",
            "message": "This is ridiculous. The room is filthy and nobody is at the reception. Send a manager NOW or I am leaving.",
            "timestamp": "2026-05-16T15:00:00Z",
            "booking_ref": "NIS-2024-1102",
            "property_id": "villa-b1"
        }
    }
]

def main():
    print("\n--- RUNNING FRESH DATA TESTS ---\n")
    for s in SCENARIOS:
        print(f"[{s['label']}]")
        print(f"Guest Message: {s['payload']['message']}")
        try:
            req = urllib.request.Request(
                f"{BASE}/webhook/message",
                data=json.dumps(s["payload"]).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req) as r:
                res = json.loads(r.read())
                print(f"-> Language Detected: {res['detected_language']}")
                print(f"-> Urgency Priority: {res['priority_level']}")
                print(f"-> Action Routed: {res['action']}")
                print("-> Drafted AI Reply:")
                for line in res['drafted_reply'].split('\n'):
                    print(f"   {line}")
        except Exception as e:
            print(f"Error: {e}")
        print("\n" + "="*60 + "\n")

if __name__ == "__main__":
    main()
