"""Exercise a freshly provisioned disposable deployment over verified HTTPS.

Read credentials from stdin, never arguments or environment variables. This
script runs in the proxy's network namespace with only the CA secret mounted.
"""

import json
import ssl
import sys
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPSHandler, ProxyHandler, Request, build_opener


def verify(credentials: dict) -> dict[str, int]:
    context = ssl.create_default_context(cafile="/run/secrets/ca_cert")
    client = build_opener(ProxyHandler({}), HTTPSHandler(context=context))
    checks: dict[str, int] = {}
    authorization: dict[str, str] = {}

    def request(name, path, *, method="GET", payload=None, status=200, headers=None):
        data = None if payload is None else json.dumps(payload).encode()
        message = Request(
            "https://localhost:8443" + path,
            data=data,
            method=method,
            headers={
                **authorization,
                "Content-Type": "application/json",
                **(headers or {}),
            },
        )
        try:
            response = client.open(message, timeout=20)
        except HTTPError as error:
            response = error
        with response:
            checks[name] = response.code
            if response.code != status:
                raise RuntimeError(f"{name}: expected HTTP {status}, got {response.code}")
            body = response.read()
            if response.code == 204 or response.headers.get_content_type() != "application/json":
                return None
            return json.loads(body)

    request("ready", "/health/ready")
    request("missing_token", "/v1/auth/me", status=401)
    token = request("login", "/v1/auth/token", method="POST", payload=credentials)
    authorization["Authorization"] = "Bearer " + token["access_token"]
    identity = request("identity", "/v1/auth/me")
    if identity["roles"] != ["ADMIN"] or identity["tenant_id"] != credentials["tenant_id"]:
        raise RuntimeError("The provisioned identity does not have the expected tenant and role")
    resource = request(
        "resource",
        "/v1/resources",
        method="POST",
        status=201,
        payload={"name": "Verification calendar", "kind": "BUSINESS_CALENDAR"},
    )
    service = request(
        "service",
        "/v1/services",
        method="POST",
        status=201,
        payload={
            "title": "Verification service",
            "duration_minutes": 20,
            "base_price": "25.00",
            "currency": "USD",
        },
    )
    qualification = request(
        "qualification",
        "/v1/resource-services",
        method="POST",
        status=201,
        payload={"resource_id": resource["id"], "service_id": service["id"]},
    )
    day = (datetime.now(timezone.utc) + timedelta(days=3)).date()
    request(
        "schedule",
        "/v1/weekly-schedules",
        method="POST",
        status=201,
        payload={
            "resource_id": resource["id"],
            "weekday": (day.weekday() + 2) % 7,
            "start_time": "09:00:00",
            "end_time": "12:00:00",
            "valid_from": day.isoformat(),
        },
    )
    customer = request(
        "customer",
        "/v1/customers",
        method="POST",
        status=201,
        payload={"membership_code": "VERIFY-001", "first_name": "Verification"},
    )
    query = urlencode({"resource_service_id": qualification["id"], "day": day.isoformat()})
    slots = request("availability", "/v1/availability?" + query)
    if not slots:
        raise RuntimeError("A fresh calendar has no available slots")
    payload = {
        "customer_id": customer["id"],
        "resource_service_id": qualification["id"],
        "start_at": slots[0],
    }
    appointment = request("booking", "/v1/appointments", method="POST", payload=payload, status=201)
    request("overlap_rejected", "/v1/appointments", method="POST", payload=payload, status=422)
    path = f"/v1/appointments/{appointment['id']}"
    persisted = request("persisted_booking", path)
    if persisted["status"] != "PENDING" or persisted["amount_at_booking"] != "25.00":
        raise RuntimeError("Booking state or price was not persisted")
    request("confirm", path + "/status", method="POST", payload={"new_status": "CONFIRMED"})
    request(
        "cancel",
        path + "/status",
        method="POST",
        payload={"new_status": "CANCELLED_BY_PROVIDER", "reason": "Deployment verification"},
    )
    events = request("events", path + "/events")
    if [event["to_status"] for event in events] != [
        "PENDING",
        "CONFIRMED",
        "CANCELLED_BY_PROVIDER",
    ]:
        raise RuntimeError("Booking audit history is incomplete")
    if slots[0] not in request("released_slot", "/v1/availability?" + query):
        raise RuntimeError("Cancellation did not release the reserved slot")
    request("host_rejected", "/v1/services", headers={"Host": "foreign.invalid"}, status=400)
    return checks


if __name__ == "__main__":
    try:
        result = verify(json.load(sys.stdin))
    except Exception as error:
        # Do not echo credentials, responses or request headers on failure.
        print(f"Deployment verification failed: {type(error).__name__}: {error}", file=sys.stderr)
        raise SystemExit(1) from None
    print(json.dumps(result, indent=2))
