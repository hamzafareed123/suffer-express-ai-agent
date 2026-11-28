"""Domain exceptions for the service layer."""


class DomainError(Exception):
    """Base domain error."""

    def __init__(self, message: str, code: str = "error"):
        self.message = message
        self.code = code
        super().__init__(message)


class NotFoundError(DomainError):
    def __init__(self, message: str = "Not found"):
        super().__init__(message, code="not_found")


class SeatUnavailableError(DomainError):
    def __init__(self, message: str = "One or more selected seats are no longer available"):
        super().__init__(message, code="seat_unavailable")


class HoldExpiredError(DomainError):
    def __init__(self, message: str = "Seat hold has expired. Please try again."):
        super().__init__(message, code="hold_expired")


class ValidationError(DomainError):
    def __init__(self, message: str = "Validation failed"):
        super().__init__(message, code="validation_error")
