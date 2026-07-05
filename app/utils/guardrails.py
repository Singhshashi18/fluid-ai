"""Request validation and guardrails."""

import re

BLOCKED_PATTERNS = [
    r"\b(hack|exploit|malware|ransomware)\b",
    r"\b(credit\s*card|ssn|social\s*security)\b",
    r"\b(illegal|weapon|bomb)\b",
]

MAX_REQUEST_LENGTH = 5000
MIN_REQUEST_LENGTH = 5


class GuardrailError(Exception):
    def __init__(self, message: str, code: str = "guardrail_violation"):
        self.message = message
        self.code = code
        super().__init__(message)


def validate_request(request: str) -> str:
    cleaned = request.strip()

    if len(cleaned) < MIN_REQUEST_LENGTH:
        raise GuardrailError("Request is too short. Please provide at least 5 characters.")

    if len(cleaned) > MAX_REQUEST_LENGTH:
        raise GuardrailError(f"Request exceeds maximum length of {MAX_REQUEST_LENGTH} characters.")

    lowered = cleaned.lower()
    for pattern in BLOCKED_PATTERNS:
        if re.search(pattern, lowered):
            raise GuardrailError(
                "Request contains prohibited content and cannot be processed.",
                code="prohibited_content",
            )

    if cleaned.count("http") > 5:
        raise GuardrailError("Too many URLs in request. Please simplify your input.")

    return cleaned
