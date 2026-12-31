"""Regression coverage for version 0.2.0 UI-facing read contracts."""

from datetime import datetime, timedelta

import pytest
from conftest import native, owner_connection, raises_sqlstate
from sqlalchemy import text
from sqlalchemy.orm import Session
from test_api import api_settings as api_settings
from test_api import client as client
from test_api import headers

from omnibook import services as svc
from omnibook.api.routes.records import escape_like
from omnibook.auth import hash_password
from omnibook.db import models as m
from omnibook.db.session import Principal, transaction


def _add_outsider(db) -> None:
    encoded = hash_password(db["password"])
    with owner_connection(db) as connection:
        with Session(bind=connection) as session:
            session.add(m.Users(id=6, username="outsider_demo", password_hash=encoded))
            session.add(m.TenantMemberships(tenant_id=2, id=77, user_id=6))
            session.add(m.MembershipRoles(tenant_id=2, membership_id=77, role_id=4))
            session.flush()


def _book(db, customer_id: int, start_at: datetime) -> tuple[int, datetime]:
    with transaction(db["engine"], Principal(1, 1)) as session:
        row = svc.book(
            session,
            customer_id=customer_id,
            resource_service_id=9,
            start_at=start_at,
            form_schema_id=1,
            custom_data={"chief_complaint": "filter regression"},
        )
        return row.id, row.start_at


def _seed_filter_appointments(db) -> dict[str, tuple[int, datetime]]:
    start = db["start"]
    first_id, first_at = _book(db, 7, start)
    second_id, second_at = _book(db, 8, start + timedelta(minutes=180))
    third_id, third_at = _book(db, 7, start + timedelta(minutes=240))
    fourth_id, fourth_at = _book(db, 8, start + timedelta(minutes=300))
    with transaction(db["engine"], Principal(1, 1)) as session:
        svc.change_status(session, first_id, "CONFIRMED")
        svc.change_status(session, second_id, "CANCELLED_BY_PROVIDER")
    return {
        "first": (first_id, first_at),
        "second": (second_id, second_at),
        "third": (third_id, third_at),
        "fourth": (fourth_id, fourth_at),
    }


def _insert_search_customers(db) -> None:
    rows = [
        ("WILD%CODE", "Percent", "Literal"),
        ("WILD_CODE", "Underscore", "Literal"),
        ("WILD\\CODE", "Backslash", "Literal"),
    ]
    with owner_connection(db) as connection:
        with Session(bind=connection) as session:
            for index, (code, first, last) in enumerate(rows, start=1):
                customer = m.Customers(
                    tenant_id=1,
                    membership_code=code,
                    first_name=first,
                    last_name=last,
                )
                session.add(customer)
                session.flush()
                session.add(
                    m.CustomerPhones(
                        tenant_id=1,
                        customer_id=customer.id,
                        phone_number=f"+1202555090{index}",
                    )
                )
            session.flush()


def test_escape_like_escapes_only_sql_wildcards() -> None:
    assert escape_like("a%b_c\\d") == "a\\%b\\_c\\\\d"
    assert escape_like("plain") == "plain"


def test_memberships_include_username_and_sorted_roles_without_foreign_users(client, db):
    _add_outsider(db)
    admin = headers(client, tenant=1, user=1)
    response = client.get("/v1/memberships", headers=admin)
    assert response.status_code == 200, response.text
    assert "password_hash" not in response.text
    items = response.json()["items"]
    by_id = {item["id"]: item for item in items}
    assert set(by_id) == {1, 2, 3, 4, 5}
    assert by_id[1]["username"] == "admin_demo"
    assert by_id[1]["roles"] == ["ADMIN", "RECEPTIONIST"]
    assert by_id[2]["username"] == "desk_demo"
    assert by_id[2]["roles"] == ["RECEPTIONIST"]
    assert by_id[3]["username"] == "staff_demo"
    assert by_id[3]["roles"] == ["PROVIDER"]
    assert by_id[4]["username"] == "customer_demo"
    assert by_id[4]["roles"] == ["CUSTOMER"]
    assert by_id[5]["username"] == "other_demo"
    assert by_id[5]["roles"] == ["CUSTOMER"]
    assert "outsider_demo" not in response.text
    assert response.json()["next_cursor"] is None

    detail = client.get("/v1/memberships/2", headers=admin)
    assert detail.status_code == 200, detail.text
    assert detail.json()["username"] == "desk_demo"
    assert detail.json()["roles"] == ["RECEPTIONIST"]
    assert "password_hash" not in detail.text

    foreign = client.get("/v1/memberships/77", headers=admin)
    assert foreign.status_code == 404
    tenant_two = client.get("/v1/memberships/77", headers=headers(client, tenant=2, user=1))
    assert tenant_two.status_code == 200, tenant_two.text
    assert tenant_two.json()["username"] == "outsider_demo"
    assert tenant_two.json()["roles"] == ["CUSTOMER"]

    patched = client.patch(
        "/v1/memberships/2", headers=admin, json={"supervisor_membership_id": None}
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["username"] == "desk_demo"
    assert patched.json()["roles"] == ["RECEPTIONIST"]


@pytest.mark.parametrize("user", [2, 3, 4, 5])
def test_memberships_directory_remains_administrator_only(client, db, user):
    _add_outsider(db)
    auth = headers(client, tenant=1, user=user)
    assert client.get("/v1/memberships", headers=auth).status_code == 403
    assert client.get("/v1/memberships/1", headers=auth).status_code == 403
    assert (
        client.patch("/v1/memberships/2", headers=auth, json={"status": "INACTIVE"}).status_code
        == 403
    )


def test_users_rls_limits_runtime_username_reads_to_active_tenant_members(db):
    _add_outsider(db)
    with native(db, tenant=1, user=1) as connection:
        rows = connection.execute(
            text('SELECT id, username FROM omnibook."Users" ORDER BY id')
        ).all()
        assert [(row[0], row[1]) for row in rows] == [
            (1, "admin_demo"),
            (2, "desk_demo"),
            (3, "staff_demo"),
            (4, "customer_demo"),
            (5, "other_demo"),
        ]
    with native(db, tenant=1, user=2) as connection:
        assert connection.execute(text('SELECT username FROM omnibook."Users"')).all() == []
    with native(db, tenant=2, user=1) as connection:
        rows = connection.execute(text('SELECT username FROM omnibook."Users" ORDER BY id')).all()
        assert [row[0] for row in rows] == ["admin_demo", "outsider_demo"]
    with native(db, tenant=1, user=1) as connection:
        with raises_sqlstate("42501"):
            connection.execute(text('SELECT password_hash FROM omnibook."Users"'))
        connection.rollback()
        with raises_sqlstate("42501"):
            connection.execute(text('SELECT * FROM omnibook."Users"'))
        connection.rollback()
    with owner_connection(db) as connection:
        assert connection.scalar(
            text("SELECT relrowsecurity FROM pg_class WHERE oid='omnibook.\"Users\"'::regclass")
        )
        assert (
            connection.scalar(
                text(
                    "SELECT count(*) FROM pg_policies WHERE schemaname='omnibook' "
                    "AND tablename='Users' AND policyname='read_tenant_members'"
                )
            )
            == 1
        )


def test_appointment_filters_are_inclusive_ordered_and_paginated(client, db):
    extra = _seed_filter_appointments(db)
    admin = headers(client)

    all_page = client.get("/v1/appointments", headers=admin)
    assert all_page.status_code == 200, all_page.text
    all_ids = [item["id"] for item in all_page.json()["items"]]
    assert all_ids == sorted(all_ids)
    assert all_ids == [
        20,
        extra["first"][0],
        extra["second"][0],
        extra["third"][0],
        extra["fourth"][0],
    ]

    confirmed = client.get(
        "/v1/appointments", headers=admin, params={"status": "CONFIRMED"}
    ).json()["items"]
    assert [item["id"] for item in confirmed] == [extra["first"][0]]

    for_customer = client.get("/v1/appointments", headers=admin, params={"customer_id": 7}).json()[
        "items"
    ]
    assert [item["id"] for item in for_customer] == [
        20,
        extra["first"][0],
        extra["third"][0],
    ]

    for_pair = client.get(
        "/v1/appointments", headers=admin, params={"resource_service_id": 9}
    ).json()["items"]
    assert len(for_pair) == 5
    assert (
        client.get(
            "/v1/appointments", headers=admin, params={"resource_service_id": 999999}
        ).json()["items"]
        == []
    )

    start_from = extra["first"][1].isoformat()
    start_to = extra["third"][1].isoformat()
    in_range = client.get(
        "/v1/appointments",
        headers=admin,
        params={"start_from": start_from, "start_to": start_to},
    ).json()["items"]
    assert [item["id"] for item in in_range] == [
        extra["first"][0],
        extra["second"][0],
        extra["third"][0],
    ]
    exact = client.get(
        "/v1/appointments",
        headers=admin,
        params={"start_from": start_from, "start_to": start_from},
    ).json()["items"]
    assert [item["id"] for item in exact] == [extra["first"][0]]

    combined = client.get(
        "/v1/appointments",
        headers=admin,
        params={"customer_id": 7, "status": "PENDING", "start_from": start_from},
    ).json()["items"]
    assert [item["id"] for item in combined] == [extra["third"][0]]

    collected: list[int] = []
    after = 0
    first_page = client.get(
        "/v1/appointments",
        headers=admin,
        params={"start_from": start_from, "start_to": start_to, "limit": 1},
    ).json()
    assert first_page["next_cursor"] == extra["first"][0]
    for _ in range(5):
        page = client.get(
            "/v1/appointments",
            headers=admin,
            params={
                "start_from": start_from,
                "start_to": start_to,
                "limit": 1,
                "after": after,
            },
        ).json()
        collected.extend(item["id"] for item in page["items"])
        after = page["next_cursor"]
        if after is None:
            break
    assert collected == [extra["first"][0], extra["second"][0], extra["third"][0]]
    assert len(collected) == len(set(collected))


@pytest.mark.parametrize(
    "params",
    [
        {"start_from": "2035-01-08T12:00:00+03:30", "start_to": "2035-01-08T10:00:00+03:30"},
        {"start_from": "2035-01-08T10:00:00"},
        {"start_to": "not-a-date"},
        {"status": "UNKNOWN"},
        {"customer_id": "0"},
        {"customer_id": "1.0"},
        {"customer_id": "abc"},
        {"resource_service_id": "-1"},
        {"resource_service_id": "9223372036854775808"},
    ],
)
def test_appointment_filters_reject_invalid_input(client, params):
    response = client.get("/v1/appointments", headers=headers(client), params=params)
    assert response.status_code == 422, response.text


def test_appointment_filters_preserve_rls_for_customers(client, db):
    extra = _seed_filter_appointments(db)
    own_headers = headers(client, tenant=1, user=4)
    own = client.get("/v1/appointments", headers=own_headers).json()["items"]
    assert [item["id"] for item in own] == [
        20,
        extra["first"][0],
        extra["third"][0],
    ]
    hidden = client.get("/v1/appointments", headers=own_headers, params={"customer_id": 8}).json()[
        "items"
    ]
    assert hidden == []
    other_customer = headers(client, tenant=1, user=5)
    visible = client.get(
        "/v1/appointments", headers=other_customer, params={"customer_id": 8}
    ).json()["items"]
    assert [item["id"] for item in visible] == [extra["second"][0], extra["fourth"][0]]
    assert (
        client.get("/v1/appointments", headers=other_customer, params={"customer_id": 7}).json()[
            "items"
        ]
        == []
    )


def test_customers_search_escapes_wildcards_and_paginates(client, db):
    _insert_search_customers(db)
    admin = headers(client)

    percent = client.get("/v1/customers", headers=admin, params={"q": "%"}).json()["items"]
    assert [item["membership_code"] for item in percent] == ["WILD%CODE"]
    underscore = client.get("/v1/customers", headers=admin, params={"q": "_"}).json()["items"]
    assert [item["membership_code"] for item in underscore] == ["WILD_CODE"]
    backslash = client.get("/v1/customers", headers=admin, params={"q": "\\"}).json()["items"]
    assert [item["membership_code"] for item in backslash] == ["WILD\\CODE"]

    wild = client.get("/v1/customers", headers=admin, params={"q": "  wIlD  "}).json()["items"]
    assert [item["membership_code"] for item in wild] == [
        "WILD%CODE",
        "WILD_CODE",
        "WILD\\CODE",
    ]
    assert (
        len(client.get("/v1/customers", headers=admin, params={"q": "literal"}).json()["items"])
        == 3
    )
    by_code = client.get("/v1/customers", headers=admin, params={"q": "c007"}).json()
    assert [item["membership_code"] for item in by_code["items"]] == ["C007"]
    by_name = client.get("/v1/customers", headers=admin, params={"q": " alice "}).json()
    assert [item["membership_code"] for item in by_name["items"]] == ["C007"]
    all_customers = client.get("/v1/customers", headers=admin, params={"q": "   "}).json()
    assert len(all_customers["items"]) == 5
    assert all_customers["next_cursor"] is None

    page_one = client.get("/v1/customers", headers=admin, params={"q": "wild", "limit": 1}).json()
    assert len(page_one["items"]) == 1 and page_one["next_cursor"] is not None
    page_two = client.get(
        "/v1/customers",
        headers=admin,
        params={"q": "wild", "limit": 1, "after": page_one["next_cursor"]},
    ).json()
    assert len(page_two["items"]) == 1
    assert page_two["next_cursor"] is not None
    page_three = client.get(
        "/v1/customers",
        headers=admin,
        params={"q": "wild", "limit": 1, "after": page_two["next_cursor"]},
    ).json()
    assert len(page_three["items"]) == 1
    assert page_three["next_cursor"] is None
    codes = [
        page_one["items"][0]["membership_code"],
        page_two["items"][0]["membership_code"],
        page_three["items"][0]["membership_code"],
    ]
    assert codes == ["WILD%CODE", "WILD_CODE", "WILD\\CODE"]


@pytest.mark.parametrize("query", ["a" * 101, " " + "a" * 101 + " "])
def test_customers_search_rejects_oversized_query(client, query):
    response = client.get("/v1/customers", headers=headers(client), params={"q": query})
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation_failed"
    allowed = client.get(
        "/v1/customers",
        headers=headers(client),
        params={"q": " " + "a" * 100 + " "},
    )
    assert allowed.status_code == 200, allowed.text


def test_customers_search_preserves_rls_for_customer_and_provider(client, db):
    _insert_search_customers(db)
    customer = headers(client, tenant=1, user=4)
    assert client.get("/v1/customers", headers=customer, params={"q": "wild"}).json()["items"] == []
    own = client.get("/v1/customers", headers=customer, params={"q": "c00"}).json()["items"]
    assert [item["membership_code"] for item in own] == ["C007"]
    provider = headers(client, tenant=1, user=3)
    assert client.get("/v1/customers", headers=provider, params={"q": "wild"}).json()["items"] == []
    provider_visible = client.get("/v1/customers", headers=provider, params={"q": "c00"}).json()[
        "items"
    ]
    assert [item["membership_code"] for item in provider_visible] == ["C007"]


def test_openapi_documents_new_query_parameters_and_membership_fields(client):
    schema = client.app.openapi()
    appointment_params = {
        item["name"] for item in schema["paths"]["/v1/appointments"]["get"]["parameters"]
    }
    assert {
        "start_from",
        "start_to",
        "status",
        "resource_service_id",
        "customer_id",
        "limit",
        "after",
    } <= appointment_params
    customer_params = {
        item["name"] for item in schema["paths"]["/v1/customers"]["get"]["parameters"]
    }
    assert "q" in customer_params
    membership_props = schema["components"]["schemas"]["MembershipView"]["properties"]
    assert {"username", "roles"} <= set(membership_props)
    assert "password_hash" not in schema["components"]["schemas"]["MembershipView"].get(
        "properties", {}
    )
    assert schema["info"]["version"] == "0.2.0"
