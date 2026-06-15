"""
Input Validators
=================
Custom Pydantic v2 field validators and standalone validation helpers
for Indian-specific data formats.
"""
import re
import phonenumbers
from phonenumbers import NumberParseException


# ─────────────────────────────────────────────────────────────────────────────
# Regex Patterns
# ─────────────────────────────────────────────────────────────────────────────

EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$")
PAN_REGEX = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]{1}$")
GSTIN_REGEX = re.compile(
    r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$"
)
PIN_CODE_REGEX = re.compile(r"^[1-9][0-9]{5}$")
URL_REGEX = re.compile(
    r"^(https?:\/\/)?"
    r"(([a-z\d]([a-z\d-]*[a-z\d])*)\.)+[a-z]{2,}"
    r"(\:\d+)?(\/[-a-z\d%_.~+]*)*"
    r"(\?[;&a-z\d%_.~+=-]*)?"
    r"(\#[-a-z\d_]*)?$",
    re.IGNORECASE,
)


def validate_email(email: str) -> str:
    """Validate email address format."""
    email = email.strip().lower()
    if not EMAIL_REGEX.match(email):
        raise ValueError(f"'{email}' is not a valid email address.")
    return email


def validate_phone_number(phone: str, country: str = "IN") -> str:
    """
    Validate and normalise an Indian phone number.
    Returns E.164 format (e.g., +919876543210).
    """
    try:
        parsed = phonenumbers.parse(phone, country)
        if not phonenumbers.is_valid_number(parsed):
            raise ValueError(f"'{phone}' is not a valid phone number.")
        return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    except NumberParseException:
        raise ValueError(f"'{phone}' could not be parsed as a phone number.")


def validate_password_strength(password: str) -> str:
    """
    Validate password strength:
    - At least 8 characters
    - At least one uppercase letter
    - At least one lowercase letter
    - At least one digit
    - At least one special character
    """
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if not re.search(r"[A-Z]", password):
        raise ValueError("Password must contain at least one uppercase letter.")
    if not re.search(r"[a-z]", password):
        raise ValueError("Password must contain at least one lowercase letter.")
    if not re.search(r"\d", password):
        raise ValueError("Password must contain at least one digit.")
    if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
        raise ValueError("Password must contain at least one special character.")
    return password


def validate_pan(pan: str) -> str:
    """Validate Indian PAN card number format."""
    pan = pan.strip().upper()
    if not PAN_REGEX.match(pan):
        raise ValueError(f"'{pan}' is not a valid PAN number.")
    return pan


def validate_pincode(pincode: str) -> str:
    """Validate Indian PIN code."""
    if not PIN_CODE_REGEX.match(pincode):
        raise ValueError(f"'{pincode}' is not a valid Indian PIN code.")
    return pincode


def validate_gstin(gstin: str) -> str:
    """Validate Indian GSTIN."""
    gstin = gstin.strip().upper()
    if not GSTIN_REGEX.match(gstin):
        raise ValueError(f"'{gstin}' is not a valid GSTIN.")
    return gstin


def validate_url(url: str) -> str:
    """Validate a URL string."""
    if url and not URL_REGEX.match(url):
        raise ValueError(f"'{url}' is not a valid URL.")
    return url


def sanitize_string(value: str, max_length: int = 500) -> str:
    """Strip whitespace and enforce max length."""
    value = value.strip()
    if len(value) > max_length:
        raise ValueError(f"Value exceeds maximum length of {max_length} characters.")
    return value
