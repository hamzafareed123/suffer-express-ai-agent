"""Credential-free checks for agent configuration and confirmation behavior."""

from __future__ import annotations

from datetime import datetime, time, timedelta
import json
from zoneinfo import ZoneInfo

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from app.agent import graph, llm, tools
from app.agent.actions import booking_actions, display_payment_status
from app.agent.prompts import (
    build_confirmation_text,
    build_success_text,
    build_system_prompt,
    detect_language,
    detect_latest_language,
)
from app.agent.runner import _collect_actions
from app.config import settings
from app.db import get_conn


def _seed_trip_for_agent_confirmation():
    with get_conn() as conn:
        origin = conn.execute("INSERT INTO cities (name) VALUES ('Islamabad') RETURNING id").fetchone()["id"]
        destination = conn.execute("INSERT INTO cities (name) VALUES ('Lahore') RETURNING id").fetchone()["id"]
        origin_terminal = conn.execute(
            "INSERT INTO terminals (city_id, name, kind, address) VALUES (%s, 'Main', 'terminal', 'Address A') RETURNING id",
            (origin,),
        ).fetchone()["id"]
        destination_terminal = conn.execute(
            "INSERT INTO terminals (city_id, name, kind, address) VALUES (%s, 'Main', 'terminal', 'Address B') RETURNING id",
            (destination,),
        ).fetchone()["id"]
        route_id = conn.execute(
            "INSERT INTO routes (from_city_id, to_city_id, distance_km, duration_minutes) VALUES (%s, %s, 380, 270) RETURNING id",
            (origin, destination),
        ).fetchone()["id"]
        departure = datetime.combine(datetime.now(ZoneInfo(settings.TIMEZONE)).date() + timedelta(days=1), time(9, 0), tzinfo=ZoneInfo(settings.TIMEZONE))
        trip_id = conn.execute(
            """INSERT INTO trips (route_id, from_terminal_id, to_terminal_id, departure_time, price_pkr, bus_type)
               VALUES (%s, %s, %s, %s, 2400, 'Business') RETURNING id""",
            (route_id, origin_terminal, destination_terminal, departure),
        ).fetchone()["id"]
        with conn.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO seats (trip_id, seat_number, status) VALUES (%s, %s, 'available')",
                [(trip_id, number) for number in range(1, 41)],
            )
        conn.execute(
            "INSERT INTO company_info (topic, title, content) VALUES ('payment', 'Payment', 'Pay at the terminal counter before boarding.')"
        )
        conn.commit()
    return trip_id


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("yes", "yes"), ("haan", "yes"), ("ہاں", "yes"),
        ("no", "no"), ("nahin", "no"), ("نہیں", "no"), ("maybe", "unclear"),
    ],
)
def test_confirmation_classifier_handles_english_and_roman_urdu(text, expected):
    assert graph.classify_confirmation(text) == expected


def test_confirmation_question_uses_payment_tool_and_keeps_seats_held(monkeypatch):
    trip_id = _seed_trip_for_agent_confirmation()
    payment_tool_calls = []

    class FakePaymentInfoTool:
        @staticmethod
        def invoke(arguments):
            payment_tool_calls.append(arguments)
            return {"topic": "payment", "content": "Pay at the terminal counter before boarding."}

    class FakeChatModel:
        def bind_tools(self, _bound_tools):
            return self

        def invoke(self, messages):
            system = "\n".join(str(message.content) for message in messages if message.type == "system")
            if "Classify the user reply" in system:
                answer = str(messages[-1].content).strip().lower()
                return AIMessage(content="YES" if answer == "yes" else "UNCLEAR")
            if "They asked a question instead of" in system:
                assert any("Pay at the terminal counter before boarding." in str(m.content) for m in messages)
                return AIMessage(content="Payment is due at the terminal before boarding.")
            return AIMessage(
                content="",
                tool_calls=[{
                    "name": "propose_booking",
                    "args": {
                        "trip_id": trip_id,
                        "seat_numbers": [2],
                        "passenger_name": "Test Passenger",
                    },
                    "id": "propose-1",
                    "type": "tool_call",
                }],
            )

    monkeypatch.setattr(graph, "get_llm", lambda: FakeChatModel())
    monkeypatch.setattr(graph, "get_company_info", FakePaymentInfoTool())
    assistant = graph.build_graph(checkpointer=MemorySaver())
    config = {"configurable": {"thread_id": "confirmation-payment-question"}}
    initial = assistant.invoke(
        {
            "messages": [HumanMessage(content="Book seat 2 from Islamabad to Lahore for Test Passenger")],
            "session_id": "confirmation-payment-question",
            "pending": None,
            "receipt_url": None,
        },
        config,
    )
    assert initial.get("__interrupt__")

    response = assistant.invoke(Command(resume="Can I pay online?"), config)
    confirmation = response["__interrupt__"][0].value["summary"]
    assert "Payment is due at the terminal" in confirmation
    assert "Please confirm this booking" in confirmation
    assert payment_tool_calls and payment_tool_calls[0] == {"topic": "payment"}
    with get_conn() as conn:
        seat = conn.execute("SELECT status, held_by FROM seats WHERE trip_id = %s AND seat_number = 2", (trip_id,)).fetchone()
        booking_count = conn.execute("SELECT COUNT(*) AS n FROM bookings").fetchone()["n"]
    assert seat == {"status": "held", "held_by": "confirmation-payment-question"}
    assert booking_count == 0

    completed = assistant.invoke(Command(resume="yes"), config)
    assert "Your booking is confirmed" in completed["messages"][-1].content
    with get_conn() as conn:
        seat_status = conn.execute("SELECT status FROM seats WHERE trip_id = %s AND seat_number = 2", (trip_id,)).fetchone()["status"]
        booking_count = conn.execute("SELECT COUNT(*) AS n FROM bookings").fetchone()["n"]
    assert seat_status == "booked"
    assert booking_count == 1


def test_system_prompt_uses_company_timezone_and_safe_online_payment_guidance():
    prompt = build_system_prompt(company="Safar Express")
    assert "official booking assistant of Safar Express" in prompt
    assert "Asia/Karachi" in prompt
    assert "never claim a payment succeeded" in prompt.lower()
    assert "Payment is not handled online" not in prompt


def test_payment_prompt_lists_test_checkout_and_terminal_without_requesting_card_details():
    prompt = build_system_prompt(company="Safar Express")
    assert "secure booking-page" in prompt
    assert "test mode; no real charge" in prompt
    assert "terminal counter" in prompt
    assert "Never ask for card details" in prompt
    assert 'payment_status "paid"' in prompt
    assert "get_booking_status" in prompt
    assert "get_company_info('refund')" in prompt
    assert "explicit confirmation step" in prompt
    assert "Never mix languages" in prompt
    assert "Ask for a name every time" in prompt
    assert "Call it only once per booking" in prompt


def test_get_booking_tool_exposes_payment_status(monkeypatch):
    monkeypatch.setattr(
        tools.booking,
        "get_booking",
        lambda code: {
            "booking_code": code,
            "status": "confirmed",
            "payment_status": "pending",
            "payment_provider": "stripe_test",
            "from_city": "Islamabad",
            "to_city": "Lahore",
            "departure_local": "Tomorrow 9:00 AM",
            "seat_numbers": [4],
            "total_price_pkr": 2400,
            "passenger_name": "Test Passenger",
            "receipt_url": "https://example.test/receipt.pdf",
            "online_payment_available": True,
        },
    )

    result = tools.get_booking.invoke({"booking_code": "SAF-TEST1"})
    assert result["payment_status"] == "unpaid"
    assert result["payment_provider"] == "stripe_test"
    assert [action["label"] for action in result["actions"]] == ["Download receipt", "View booking", "Pay online"]


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("pending", "unpaid"),
        ("pay_at_terminal", "pay at terminal"),
        ("paid", "paid"),
        ("failed", "failed"),
    ],
)
def test_payment_status_tool_labels_are_truthful(source, expected):
    assert display_payment_status(source) == expected


def test_get_booking_status_tool_returns_booking_and_payment_status(monkeypatch):
    monkeypatch.setattr(settings, "FRONTEND_BASE_URL", "https://safar.example")
    monkeypatch.setattr(
        tools.booking,
        "get_booking",
        lambda code: {
            "booking_code": code,
            "status": "confirmed",
            "payment_status": "paid",
            "departure_local": "Tomorrow 9:00 AM",
            "from_city": "Islamabad",
            "to_city": "Lahore",
            "seat_numbers": [2, 3],
        },
    )
    result = tools.get_booking_status.invoke({"booking_code": "SAF-TEST2"})
    assert result == {
        "booking_code": "SAF-TEST2",
        "status": "confirmed",
        "payment_status": "paid",
        "departure_local": "Tomorrow 9:00 AM",
        "from_city": "Islamabad",
        "to_city": "Lahore",
        "seat_numbers": [2, 3],
        "receipt_url": None,
        "online_payment_available": False,
        "actions": [{"label": "View booking", "url": "https://safar.example/booking/SAF-TEST2"}],
    }


def test_chat_runner_returns_booking_actions_from_lookup_tool(monkeypatch):
    monkeypatch.setattr(settings, "FRONTEND_BASE_URL", "http://localhost:3000")
    monkeypatch.setattr(tools.booking, "get_booking", lambda _code: {
        "booking_code": "SAF-TEST4",
        "status": "confirmed",
        "payment_status": "pending",
        "payment_provider": None,
        "from_city": "Lahore",
        "to_city": "Islamabad",
        "departure_local": "Tomorrow 9:00 AM",
        "seat_numbers": [4],
        "total_price_pkr": 2400,
        "passenger_name": "Test Passenger",
        "receipt_url": None,
        "online_payment_available": True,
    })
    actions = [
        {"label": "View booking", "url": "http://localhost:3000/booking/SAF-TEST4"},
        {"label": "Pay online", "url": "http://localhost:3000/booking/SAF-TEST4"},
    ]
    ai_message = AIMessage(content="", tool_calls=[{
            "name": "get_booking",
            "args": {"booking_code": "SAF-TEST4"},
            "id": "lookup-4",
            "type": "tool_call",
        }])
    messages = [
        ai_message,
        ToolMessage(content=json.dumps({"actions": actions}), tool_call_id="lookup-4"),
    ]
    assert _collect_actions(messages) == actions


def test_cancel_booking_tool_requires_confirmation(monkeypatch):
    cancellations = []
    monkeypatch.setattr(tools.booking, "cancel_booking", lambda code: cancellations.append(code) or {"status": "cancelled"})

    blocked = tools.cancel_booking.invoke({"booking_code": "SAF-TEST3"})
    assert isinstance(blocked, str) and "explicit user confirmation" in blocked
    assert cancellations == []

    confirmed = tools.cancel_booking.invoke({"booking_code": "SAF-TEST3", "confirmed": True})
    assert confirmed == {"status": "cancelled"}
    assert cancellations == ["SAF-TEST3"]


@pytest.mark.parametrize(("answer", "should_cancel"), [("no", False), ("yes", True)])
def test_agent_cancellation_requires_confirmation_and_reads_refund_policy(monkeypatch, answer, should_cancel):
    existing = {
        "booking_code": "SAF-CANCEL1",
        "status": "confirmed",
        "payment_status": "paid",
        "departure_local": "Tomorrow 9:00 AM",
        "from_city": "Islamabad",
        "to_city": "Lahore",
        "seat_numbers": [4],
    }
    policy_calls = []
    cancellation_calls = []

    class FakeRefundInfoTool:
        @staticmethod
        def invoke(arguments):
            policy_calls.append(arguments)
            return {"topic": "refund", "content": "Full refund before 6 hours; 50 percent within 6 hours; no refund after departure."}

    class FakeChatModel:
        def bind_tools(self, _bound_tools):
            return self

        def invoke(self, messages):
            if any(getattr(message, "tool_call_id", None) == "cancel-1" for message in messages):
                return AIMessage(content="Cancellation request processed.")
            return AIMessage(
                content="",
                tool_calls=[{
                    "name": "cancel_booking",
                    "args": {"booking_code": "SAF-CANCEL1"},
                    "id": "cancel-1",
                    "type": "tool_call",
                }],
            )

    monkeypatch.setattr(graph, "get_llm", lambda: FakeChatModel())
    monkeypatch.setattr(graph.booking, "get_booking", lambda _code: existing)
    monkeypatch.setattr(graph.booking, "cancel_booking", lambda code: cancellation_calls.append(code) or {**existing, "status": "cancelled"})
    monkeypatch.setattr(graph, "get_company_info", FakeRefundInfoTool())
    assistant = graph.build_graph(checkpointer=MemorySaver())
    config = {"configurable": {"thread_id": f"cancel-{answer}"}}

    initial = assistant.invoke(
        {
            "messages": [HumanMessage(content="Please cancel booking SAF-CANCEL1")],
            "session_id": f"cancel-{answer}",
            "pending": None,
            "receipt_url": None,
        },
        config,
    )
    assert initial.get("__interrupt__"), initial["messages"][-1].content
    summary = initial["__interrupt__"][0].value["summary"]
    assert "Full refund before 6 hours" in summary
    assert cancellation_calls == []

    assistant.invoke(Command(resume=answer), config)
    assert len(policy_calls) >= 1
    assert all(call == {"topic": "refund"} for call in policy_calls)
    assert cancellation_calls == (["SAF-CANCEL1"] if should_cancel else [])


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("Please book a seat", "english"),
        ("Meri booking confirm kar do", "roman_urdu"),
        ("میری بکنگ کر دیں", "urdu_script"),
    ],
)
def test_detect_language_uses_latest_message(message, expected):
    assert detect_language(message) == expected


def test_name_only_latest_message_uses_last_detectable_language():
    assert detect_latest_language([
        HumanMessage(content="Meri booking kal ke liye kar dein"),
        HumanMessage(content="Hamza Fareed"),
    ]) == "roman_urdu"


def test_confirmation_and_success_messages_match_selected_language_and_contain_no_urls(monkeypatch):
    monkeypatch.setattr(settings, "FRONTEND_BASE_URL", "https://safar.example/")
    trip = {
        "from_city": "Islamabad",
        "to_city": "Lahore",
        "departure_local": "Tomorrow 9:00 AM",
        "bus_type": "Business",
    }
    held = {"seats": [2, 3], "total_price_pkr": 4800}
    args = {"passenger_name": "Hamza Fareed"}
    booking_data = {
        "booking_code": "SAF-TEST1",
        "seat_numbers": [2, 3],
        "total_price_pkr": 4800,
        "receipt_url": "http://localhost:8000/receipts/SAF-TEST1.pdf",
        "payment_status": "pay_at_terminal",
        "online_payment_available": True,
    }
    english = build_confirmation_text(trip, held, args, "english")
    roman = build_confirmation_text(trip, held, args, "roman_urdu")
    urdu = build_confirmation_text(trip, held, args, "urdu_script")
    assert "Please confirm" in english and "Hamza Fareed" in english
    assert "Tasdeeq" in roman and "Hamza Fareed" in roman
    assert "تصدیق" in urdu and "Hamza Fareed" in urdu

    for language in ("english", "roman_urdu", "urdu_script"):
        success = build_success_text(booking_data, language)
        assert "SAF-TEST1" in success
        assert "http" not in success
    assert "Your booking is confirmed" in build_success_text(booking_data, "english")
    assert "tasdeeq ho gayi" in build_success_text(booking_data, "roman_urdu")
    assert "تصدیق" in build_success_text(booking_data, "urdu_script")
    assert [action["label"] for action in booking_actions(booking_data)] == [
        "Download receipt", "View booking", "Pay online"
    ]


def test_llm_factory_configures_ai_studio_without_network(monkeypatch):
    constructed = {}

    class FakeChatModel:
        def __init__(self, **kwargs):
            constructed.update(kwargs)

    monkeypatch.setattr(llm, "ChatGoogleGenerativeAI", FakeChatModel)
    monkeypatch.setattr(settings, "LLM_PROVIDER", "ai_studio")
    monkeypatch.setattr(settings, "GEMINI_MODEL", "gemini-test")
    monkeypatch.setattr(settings, "GOOGLE_API_KEY", "test-key")

    model = llm.get_llm()
    assert isinstance(model, FakeChatModel)
    assert constructed == {"model": "gemini-test", "google_api_key": "test-key", "temperature": 0.2}


def test_llm_factory_configures_vertex_with_adc_without_api_key(monkeypatch):
    constructed = {}

    class FakeChatModel:
        def __init__(self, **kwargs):
            constructed.update(kwargs)

    monkeypatch.setattr(llm, "ChatGoogleGenerativeAI", FakeChatModel)
    monkeypatch.setattr(settings, "LLM_PROVIDER", "vertex")
    monkeypatch.setattr(settings, "GOOGLE_CLOUD_PROJECT", "safarai-buildathon")
    monkeypatch.setattr(settings, "GOOGLE_CLOUD_LOCATION", "global")
    monkeypatch.setattr(settings, "GEMINI_MODEL", "gemini-4-hydrogen")

    model = llm.get_llm()
    assert isinstance(model, FakeChatModel)
    assert constructed == {
        "model": "gemini-4-hydrogen",
        "project": "safarai-buildathon",
        "location": "global",
        "vertexai": True,
    }


def test_vertex_provider_requires_project(monkeypatch):
    monkeypatch.setattr(settings, "LLM_PROVIDER", "vertex")
    monkeypatch.setattr(settings, "GOOGLE_CLOUD_PROJECT", "  ")
    with pytest.raises(ValueError, match="GOOGLE_CLOUD_PROJECT is required"):
        llm.get_llm()


def test_list_trips_tool_calls_catalog_and_limits_displayed_results(monkeypatch):
    calls = []
    monkeypatch.setattr(
        tools.catalog,
        "list_trips",
        lambda *args: calls.append(args) or [{"trip_id": trip_id} for trip_id in range(10)],
    )

    result = tools.list_trips.invoke({"from_city": "Islamabad", "to_city": "Lahore", "date": "2026-12-01"})
    assert calls == [("Islamabad", "Lahore", "2026-12-01", None)]
    assert result["count"] == 10
    assert len(result["trips"]) == 8


def test_close_agent_closes_and_resets_checkpoint_pool(monkeypatch):
    closed = []

    class FakePool:
        def close(self):
            closed.append(True)

    monkeypatch.setattr("app.agent.runner._checkpoint_pool", FakePool())
    monkeypatch.setattr("app.agent.runner._checkpointer", object())
    monkeypatch.setattr("app.agent.runner._graph", object())

    from app.agent import runner

    runner.close_agent()
    assert closed == [True]
    assert runner._checkpoint_pool is None
    assert runner._checkpointer is None
    assert runner._graph is None
