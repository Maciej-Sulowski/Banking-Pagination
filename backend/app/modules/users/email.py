# 254 characters is the maximum length of a valid email address (RFC 5321).
EMAIL_MAX_LENGTH = 254


def normalize_email(email: str) -> str:
    """Return the form in which emails are stored and compared."""
    return email.strip().lower()
