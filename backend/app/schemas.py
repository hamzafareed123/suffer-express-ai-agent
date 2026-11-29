"""Pydantic request/response models for the REST API."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    database: str


class HoldRequest(BaseModel):
    trip_id: int
    seat_numbers: list[int] = Field(min_length=1)
    session_id: str = Field(min_length=1)


class ReleaseRequest(BaseModel):
    trip_id: int
    seat_numbers: list[int] = Field(min_length=1)
    session_id: str = Field(min_length=1)


class ConfirmRequest(BaseModel):
    trip_id: int
    seat_numbers: list[int] = Field(min_length=1)
    session_id: str = Field(min_length=1)
    passenger_name: str = Field(min_length=2, max_length=60)
    passenger_phone: str = Field(min_length=10, max_length=20)
    passenger_email: str = Field(min_length=5, max_length=254)


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1)
    message: str = Field(min_length=1, max_length=500)


class ChatResponse(BaseModel):
    reply: str
    awaiting_confirmation: bool = False
    actions: list[dict[str, str]] = Field(default_factory=list)
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)


class AdminLoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=256)


class SafepayWebhook(BaseModel):
    token: str = Field(min_length=1, max_length=120)
    type: str = Field(min_length=1, max_length=120)
    data: dict[str, Any]


class ErrorBody(BaseModel):
    error: str
    message: str
