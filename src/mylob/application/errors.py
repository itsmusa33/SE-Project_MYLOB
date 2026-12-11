class AppError(Exception):
    """Base class for errors the API layer maps to HTTP status codes."""


class ValidationFailed(AppError):      # 422
    pass


class NotFound(AppError):              # 404
    pass


class Conflict(AppError):              # 409
    pass


class Unauthorized(AppError):          # 401
    pass
