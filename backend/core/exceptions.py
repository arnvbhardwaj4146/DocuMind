"""Domain exceptions mapped cleanly to consistent HTTP JSON error responses."""


class DocuMindError(Exception):
    """Base application exception carrying an HTTP status and machine error code."""

    status_code: int = 500
    error_code: str = "INTERNAL_ERROR"

    def __init__(
        self,
        detail: str,
        *,
        status_code: int | None = None,
        error_code: str | None = None,
    ) -> None:
        """Initialize domain error with user-safe detail message."""
        super().__init__(detail)
        self.detail = detail
        if status_code is not None:
            self.status_code = status_code
        if error_code is not None:
            self.error_code = error_code


class ValidationError(DocuMindError):
    """Raised when request parameters or upload payload fail validation."""

    status_code = 400
    error_code = "INVALID_QUERY"


class EmptyFileError(DocuMindError):
    """Raised when an uploaded file has zero bytes."""

    status_code = 400
    error_code = "EMPTY_FILE"


class UnsupportedFileTypeError(DocuMindError):
    """Raised when an uploaded file extension or header is outside the MVP allowlist."""

    status_code = 415
    error_code = "UNSUPPORTED_FILE_TYPE"


class FileTooLargeError(DocuMindError):
    """Raised when an uploaded file exceeds the fixed 10 MB maximum."""

    status_code = 413
    error_code = "FILE_TOO_LARGE"


class CorruptedFileError(DocuMindError):
    """Raised when a document is encrypted, corrupted, or has unreadable encoding."""

    status_code = 400
    error_code = "CORRUPTED_FILE"


class NotFoundError(DocuMindError):
    """Raised when a requested document cannot be found."""

    status_code = 404
    error_code = "DOCUMENT_NOT_FOUND"


class DocumentNotReadyError(DocuMindError):
    """Raised when AI operations target a document whose status is not ready."""

    status_code = 400
    error_code = "DOCUMENT_NOT_READY"


class AINotConfiguredError(DocuMindError):
    """Raised when AI operations are requested without configured AI credentials."""

    status_code = 502
    error_code = "AI_NOT_CONFIGURED"


class AIProviderError(DocuMindError):
    """Raised when the external AI provider returns an error or invalid response."""

    status_code = 502
    error_code = "AI_PROVIDER_ERROR"


class AITimeoutError(DocuMindError):
    """Raised when an AI provider call exceeds the configured timeout."""

    status_code = 504
    error_code = "AI_TIMEOUT"
