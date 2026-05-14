"""Custom exceptions for CineCircle."""


class CineCircleException(Exception):
    """Base exception for CineCircle."""

    def __init__(self, message: str, code: str, status_code: int = 400):
        self.message = message
        self.code = code
        self.status_code = status_code
        super().__init__(self.message)


class RoomNotFound(CineCircleException):
    """Raised when a room is not found."""

    def __init__(self, message: str = "Room not found"):
        super().__init__(message, "ROOM_NOT_FOUND", 404)


class MovieAlreadyInBucket(CineCircleException):
    """Raised when trying to add a movie that already exists in the room."""

    def __init__(self, message: str = "Movie is already in this room"):
        super().__init__(message, "MOVIE_ALREADY_IN_BUCKET", 409)


class NotRoomMember(CineCircleException):
    """Raised when user is not a member of the room."""

    def __init__(self, message: str = "You are not a member of this room"):
        super().__init__(message, "NOT_ROOM_MEMBER", 403)


class DuplicateReview(CineCircleException):
    """Raised when user tries to create a duplicate review."""

    def __init__(
        self, message: str = "You have already reviewed this movie in this room"
    ):
        super().__init__(message, "DUPLICATE_REVIEW", 409)


class InvalidInviteCode(CineCircleException):
    """Raised when an invalid invite code is provided."""

    def __init__(self, message: str = "Invalid or expired invite code"):
        super().__init__(message, "INVALID_INVITE_CODE", 404)


class UserNotFound(CineCircleException):
    """Raised when a user is not found."""

    def __init__(self, message: str = "User not found"):
        super().__init__(message, "USER_NOT_FOUND", 404)


class InvalidCredentials(CineCircleException):
    """Raised when invalid credentials are provided."""

    def __init__(self, message: str = "Invalid credentials"):
        super().__init__(message, "INVALID_CREDENTIALS", 401)


class DuplicateEmail(CineCircleException):
    """Raised when email already exists."""

    def __init__(self, message: str = "Email already registered"):
        super().__init__(message, "DUPLICATE_EMAIL", 409)


class ValidationError(CineCircleException):
    """Raised when validation fails."""

    def __init__(self, message: str, code: str = "VALIDATION_ERROR"):
        super().__init__(message, code, 422)
