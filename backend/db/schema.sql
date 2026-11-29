-- Safar Express Phase 1 schema
-- Single-company system: NO companies table. Identity comes from env settings.

CREATE TABLE cities (
    id SERIAL PRIMARY KEY,
    name TEXT UNIQUE NOT NULL
);

CREATE TABLE company_info (
    topic TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    content TEXT NOT NULL
);

CREATE TABLE terminals (
    id SERIAL PRIMARY KEY,
    city_id INT NOT NULL REFERENCES cities(id),
    name TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'terminal' CHECK (kind IN ('terminal', 'pickup_point')),
    address TEXT NOT NULL,
    phone TEXT,
    notes TEXT
);

CREATE TABLE routes (
    id SERIAL PRIMARY KEY,
    from_city_id INT NOT NULL REFERENCES cities(id),
    to_city_id INT NOT NULL REFERENCES cities(id),
    distance_km INT NOT NULL,
    duration_minutes INT NOT NULL,
    UNIQUE (from_city_id, to_city_id),
    CHECK (from_city_id <> to_city_id)
);

CREATE TABLE trips (
    id SERIAL PRIMARY KEY,
    route_id INT NOT NULL REFERENCES routes(id),
    from_terminal_id INT NOT NULL REFERENCES terminals(id),
    to_terminal_id INT NOT NULL REFERENCES terminals(id),
    departure_time TIMESTAMPTZ NOT NULL,
    price_pkr INT NOT NULL CHECK (price_pkr > 0),
    bus_type TEXT NOT NULL,
    total_seats INT NOT NULL DEFAULT 40,
    status TEXT NOT NULL DEFAULT 'scheduled' CHECK (status IN ('scheduled', 'cancelled', 'departed'))
);

CREATE INDEX idx_trips_route_departure ON trips (route_id, departure_time);

CREATE TABLE bookings (
    id SERIAL PRIMARY KEY,
    booking_code TEXT UNIQUE NOT NULL,
    trip_id INT NOT NULL REFERENCES trips(id),
    passenger_name TEXT NOT NULL,
    passenger_phone TEXT NOT NULL,
    passenger_email TEXT,
    seat_numbers INT[] NOT NULL,
    total_price_pkr INT NOT NULL,
    status TEXT NOT NULL DEFAULT 'confirmed' CHECK (status IN ('confirmed', 'cancelled')),
    payment_status TEXT NOT NULL DEFAULT 'pay_at_terminal'
        CHECK (payment_status IN ('pay_at_terminal', 'pending', 'paid', 'failed', 'refund_pending', 'refunded')),
    paid_at TIMESTAMPTZ,
    receipt_path TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE seats (
    id SERIAL PRIMARY KEY,
    trip_id INT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
    seat_number INT NOT NULL,
    status TEXT NOT NULL DEFAULT 'available' CHECK (status IN ('available', 'held', 'booked')),
    held_by TEXT,
    held_until TIMESTAMPTZ,
    booking_id INT REFERENCES bookings(id),
    UNIQUE (trip_id, seat_number)
);

CREATE INDEX idx_seats_trip_status ON seats (trip_id, status);

CREATE TABLE email_outbox (
    id BIGSERIAL PRIMARY KEY,
    booking_id INT NOT NULL UNIQUE REFERENCES bookings(id) ON DELETE CASCADE,
    recipient TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'sent')),
    attempts INT NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    sent_at TIMESTAMPTZ
);

CREATE INDEX idx_email_outbox_pending ON email_outbox (next_attempt_at) WHERE status = 'pending';

CREATE TABLE payments (
    id BIGSERIAL PRIMARY KEY,
    booking_id INT NOT NULL REFERENCES bookings(id),
    provider TEXT NOT NULL DEFAULT 'safepay',
    tracker_token TEXT UNIQUE NOT NULL,
    amount_minor BIGINT NOT NULL CHECK (amount_minor > 0),
    currency TEXT NOT NULL DEFAULT 'PKR',
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'paid', 'failed', 'refund_pending', 'refunded')),
    checkout_url TEXT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_payments_booking_created ON payments (booking_id, created_at DESC);

CREATE TABLE payment_webhook_events (
    event_token TEXT PRIMARY KEY,
    event_type TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
