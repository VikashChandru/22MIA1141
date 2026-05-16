import os
import json
import heapq
import requests
from datetime import datetime
from flask import Flask, jsonify, request
from dotenv import load_dotenv

from logging_middleware.log_client import Log
from vehicle_maintenance_scheduler.scheduler import schedule_vehicles


load_dotenv()

app = Flask(__name__)

BASE_URL = os.getenv(
    "TEST_SERVER_BASE_URL",
    "http://4.224.186.213/evaluation-service"
)

ACCESS_TOKEN = os.getenv("ACCESS_TOKEN")


def get_headers():
    return {
        "Authorization": f"Bearer {ACCESS_TOKEN}",
        "Content-Type": "application/json"
    }


def fetch_from_test_server(endpoint):
    if not ACCESS_TOKEN:
        raise Exception("ACCESS_TOKEN is missing. Check your .env file.")

    url = f"{BASE_URL}{endpoint}"

    Log("backend", "info", "service", f"Fetching data from {endpoint}")

    response = requests.get(
        url,
        headers=get_headers(),
        timeout=15
    )

    print("FETCH URL:", url)
    print("STATUS:", response.status_code)
    print("RESPONSE:", response.text[:500])

    if response.status_code != 200:
        raise Exception(
            f"Failed to fetch {endpoint}. "
            f"Status: {response.status_code}. "
            f"Response: {response.text[:300]}"
        )

    return response.json()


@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "message": "Backend Flask app is running",
        "available_routes": [
            "/health",
            "/debug-token",
            "/vehicle-maintenance/schedule",
            "/notifications/priority?limit=10",
            "/generate-outputs"
        ]
    }), 200


@app.route("/health", methods=["GET"])
def health():
    Log("backend", "info", "route", "Health check endpoint called")

    return jsonify({
        "status": "running",
        "message": "Backend service is active"
    }), 200


@app.route("/debug-token", methods=["GET"])
def debug_token():
    return jsonify({
        "base_url": BASE_URL,
        "token_loaded": ACCESS_TOKEN is not None,
        "token_length": len(ACCESS_TOKEN) if ACCESS_TOKEN else 0
    }), 200


@app.route("/vehicle-maintenance/schedule", methods=["GET"])
def vehicle_schedule_from_api():
    try:
        Log("backend", "info", "controller", "Vehicle scheduling started")

        depots_data = fetch_from_test_server("/depots")
        vehicles_data = fetch_from_test_server("/vehicles")

        depots = depots_data.get("depots", [])
        vehicles = vehicles_data.get("vehicles", [])

        schedules = []

        for depot in depots:
            depot_id = depot.get("ID")
            mechanic_hours = int(depot.get("MechanicHours"))

            schedule = schedule_vehicles(vehicles, mechanic_hours)

            schedules.append({
                "depotID": depot_id,
                **schedule
            })

        Log("backend", "info", "controller", "Vehicle scheduling completed")

        return jsonify({
            "message": "Vehicle maintenance schedule generated successfully",
            "schedules": schedules
        }), 200

    except Exception as e:
        Log("backend", "fatal", "handler", str(e))
        print("VEHICLE ERROR:", str(e))

        return jsonify({
            "error": "Unable to generate vehicle maintenance schedule",
            "details": str(e)
        }), 500


@app.route("/vehicle-maintenance/schedule", methods=["POST"])
def vehicle_schedule_custom():
    try:
        body = request.get_json()

        if not body:
            return jsonify({
                "error": "Request body is required"
            }), 400

        mechanic_hours = body.get("mechanicHours")
        vehicles = body.get("vehicles")

        if mechanic_hours is None or vehicles is None:
            return jsonify({
                "error": "mechanicHours and vehicles are required"
            }), 400

        result = schedule_vehicles(vehicles, int(mechanic_hours))

        return jsonify({
            "message": "Custom schedule generated successfully",
            "schedule": result
        }), 200

    except Exception as e:
        Log("backend", "fatal", "handler", str(e))

        return jsonify({
            "error": "Unable to process custom schedule",
            "details": str(e)
        }), 500


def parse_timestamp(timestamp):
    return datetime.strptime(timestamp, "%Y-%m-%d %H:%M:%S")


def notification_priority_score(notification):
    type_weight = {
        "Placement": 3,
        "Result": 2,
        "Event": 1
    }

    notification_type = notification.get("Type", "Event")
    weight_score = type_weight.get(notification_type, 0)

    try:
        time_score = parse_timestamp(notification.get("Timestamp")).timestamp()
    except Exception:
        time_score = 0

    return weight_score * 10_000_000_000 + time_score


@app.route("/notifications/priority", methods=["GET"])
def priority_notifications():
    try:
        limit = int(request.args.get("limit", 10))

        Log("backend", "info", "controller", f"Fetching top {limit} notifications")

        data = fetch_from_test_server("/notifications")
        notifications = data.get("notifications", [])

        top_notifications = heapq.nlargest(
            limit,
            notifications,
            key=notification_priority_score
        )

        result = []

        for notification in top_notifications:
            result.append({
                **notification,
                "PriorityScore": notification_priority_score(notification)
            })

        Log("backend", "info", "controller", "Priority notifications generated")

        return jsonify({
            "message": f"Top {limit} priority notifications fetched successfully",
            "notifications": result
        }), 200

    except Exception as e:
        Log("backend", "fatal", "handler", str(e))
        print("NOTIFICATION ERROR:", str(e))

        return jsonify({
            "error": "Unable to fetch priority notifications",
            "details": str(e)
        }), 500


def generate_submission_outputs():
    os.makedirs("vehicle_scheduling", exist_ok=True)

    depots_data = fetch_from_test_server("/depots")
    vehicles_data = fetch_from_test_server("/vehicles")

    depots = depots_data.get("depots", [])
    vehicles = vehicles_data.get("vehicles", [])

    schedules = []

    for depot in depots:
        schedules.append({
            "depotID": depot.get("ID"),
            **schedule_vehicles(
                vehicles,
                int(depot.get("MechanicHours"))
            )
        })

    with open(
        "vehicle_scheduling/vehicle_schedule_output.json",
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(schedules, file, indent=4)

    notifications_data = fetch_from_test_server("/notifications")
    notifications = notifications_data.get("notifications", [])

    top_notifications = heapq.nlargest(
        10,
        notifications,
        key=notification_priority_score
    )

    final_notifications = []

    for notification in top_notifications:
        final_notifications.append({
            **notification,
            "PriorityScore": notification_priority_score(notification)
        })

    with open(
        "vehicle_scheduling/priority_notifications_output.json",
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(final_notifications, file, indent=4)

    return {
        "vehicle_schedule_file": "vehicle_scheduling/vehicle_schedule_output.json",
        "priority_notifications_file": "vehicle_scheduling/priority_notifications_output.json"
    }


@app.route("/generate-outputs", methods=["GET"])
def generate_outputs_route():
    try:
        result = generate_submission_outputs()

        return jsonify({
            "message": "Submission output files generated successfully",
            "files": result
        }), 200

    except Exception as e:
        Log("backend", "fatal", "handler", str(e))
        print("OUTPUT GENERATION ERROR:", str(e))

        return jsonify({
            "error": "Unable to generate output files",
            "details": str(e)
        }), 500


if __name__ == "__main__":
    app.run(debug=True, port=5000, use_reloader=False)