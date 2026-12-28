import os
import json
import urllib.request
import urllib.error
from datetime import datetime, timezone
from flask import Flask, request

app = Flask(__name__)

VERIFY_TOKEN = os.environ.get("VERIFY_TOKEN", "edpack_verify_2026")
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_SECRET_KEY = os.environ.get("SUPABASE_SECRET_KEY")


@app.route("/", methods=["GET"])
def home():
    return "EdPack Reporting Bot is running!"


@app.route("/webhook", methods=["GET"])
def verify():
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")

    if mode == "subscribe" and token == VERIFY_TOKEN:
        return challenge, 200

    return "Verification failed", 403


def save_message(message, payload):
    if not SUPABASE_URL or not SUPABASE_SECRET_KEY:
        raise Exception("Supabase environment variables are missing")

    timestamp = message.get("timestamp")
    message_time = None

    if timestamp:
        message_time = datetime.fromtimestamp(
            int(timestamp), timezone.utc
        ).isoformat()

    message_type = message.get("type", "unknown")
    body = ""

    if message_type == "text":
        body = message.get("text", {}).get("body", "")

    record = {
        "message_id": message.get("id"),
        "sender": message.get("from"),
        "message_type": message_type,
        "message_body": body,
        "message_timestamp": message_time,
        "raw_payload": payload
    }

    url = SUPABASE_URL.rstrip("/") + "/rest/v1/whatsapp_messages"

    data = json.dumps(record).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "apikey": SUPABASE_SECRET_KEY,
            "Authorization": "Bearer " + SUPABASE_SECRET_KEY,
            "Content-Type": "application/json",
            "Prefer": "return=minimal"
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            print("Supabase save status:", response.status)
    except urllib.error.HTTPError as error:
        print("SUPABASE ERROR:", error.code)
        print(error.read().decode("utf-8", errors="replace"))
        raise


@app.route("/webhook", methods=["POST"])
def receive():
    data = request.get_json(silent=True) or {}

    try:
        # Standard WhatsApp Cloud API webhook format
        entries = data.get("entry", [])

        for entry in entries:
            for change in entry.get("changes", []):
                value = change.get("value", {})

                for message in value.get("messages", []):
                    save_message(message, data)

        # Meta webhook test sample format
        if data.get("field") == "messages":
            value = data.get("value", {})

            for message in value.get("messages", []):
                save_message(message, data)

        return "EVENT_RECEIVED", 200

    except Exception as error:
        print("Message processing error:", str(error))
        return "Processing failed", 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
