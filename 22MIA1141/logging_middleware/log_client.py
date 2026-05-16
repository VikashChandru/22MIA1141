import os
import requests


BASE_URL = os.getenv("TEST_SERVER_BASE_URL", "http://4.224.186.213/evaluation-service")
ACCESS_TOKEN = os.getenv("ACCESS_TOKEN")


VALID_STACKS = {"backend", "frontend"}
VALID_LEVELS = {"debug", "info", "warn", "error", "fatal"}

BACKEND_PACKAGES = {
    "cache", "controller", "cron_job", "db", "domain",
    "handler", "repository", "route", "service",
    "auth", "config", "middleware", "utils"
}


def Log(stack: str, level: str, package: str, message: str):
    stack = stack.lower()
    level = level.lower()
    package = package.lower()

    if stack not in VALID_STACKS:
        return None

    if level not in VALID_LEVELS:
        return None

    if package not in BACKEND_PACKAGES:
        return None

    if not ACCESS_TOKEN:
        return None

    payload = {
        "stack": stack,
        "level": level,
        "package": package,
        "message": message
    }

    headers = {
        "Authorization": f"Bearer {ACCESS_TOKEN}",
        "Content-Type": "application/json"
    }

    try:
        response = requests.post(
            f"{BASE_URL}/logs",
            json=payload,
            headers=headers,
            timeout=5
        )
        return response.json()
    except Exception:
        return None