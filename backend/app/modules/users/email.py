from typing import Annotated

from pydantic import StringConstraints

# 254 characters is the maximum length of a valid email address (RFC 5321).
EMAIL_MAX_LENGTH = 254


def normalize_email(email: str) -> str:
    """Return the form in which emails are stored and compared."""
    return email.strip().lower()


# Checks only the shape of an address. Full validation rejects some addresses that a
# user may legitimately have, such as ones on a .local domain, and would lock them out.
type EmailAddress = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        max_length=EMAIL_MAX_LENGTH,
        # Control characters are excluded too: PostgreSQL cannot store NUL in text.
        pattern=r"^[^@\s\x00-\x1f\x7f]+@[^@\s\x00-\x1f\x7f]+$",
    ),
]
