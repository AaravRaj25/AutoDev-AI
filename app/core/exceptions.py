"""Application-wide exception hierarchy, mapped to HTTP responses in main.py."""


class AutoDevError(Exception):
    """Base application exception."""

    def __init__(self, message: str, status_code: int = 500):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class NotFoundError(AutoDevError):
    def __init__(self, resource: str, identifier: str | int):
        super().__init__(f"{resource} with id '{identifier}' not found", status_code=404)


class AlreadyExistsError(AutoDevError):
    def __init__(self, resource: str, field: str, value: str):
        super().__init__(f"{resource} with {field}='{value}' already exists", status_code=409)


class InvalidCredentialsError(AutoDevError):
    def __init__(self):
        super().__init__("Invalid username or password", status_code=401)


class TokenError(AutoDevError):
    def __init__(self, message: str = "Invalid or expired token"):
        super().__init__(message, status_code=401)


class PermissionDeniedError(AutoDevError):
    def __init__(self, message: str = "You do not have permission to perform this action"):
        super().__init__(message, status_code=403)


class ValidationError(AutoDevError):
    def __init__(self, message: str):
        super().__init__(message, status_code=422)


class RateLimitExceededError(AutoDevError):
    def __init__(self, retry_after: int):
        self.retry_after = retry_after
        super().__init__(f"Rate limit exceeded. Retry after {retry_after}s", status_code=429)


class LLMProviderError(AutoDevError):
    def __init__(self, message: str):
        super().__init__(f"LLM provider error: {message}", status_code=502)


class AgentExecutionError(AutoDevError):
    def __init__(self, agent_name: str, message: str):
        super().__init__(f"Agent '{agent_name}' failed: {message}", status_code=500)


class RepositoryOperationError(AutoDevError):
    def __init__(self, message: str):
        super().__init__(f"Repository operation failed: {message}", status_code=422)
