"""
Contact Masking Filter.

Filters outgoing messages to mask personal contact information,
preventing off-platform communication. Detected patterns include:
- Saudi and international phone numbers.
- Email addresses.
- External URLs (http, https, and www prefixes).
"""

import re


# Replacement text displayed in place of masked contact information
PHONE_REPLACEMENT = '[رقم محجوب]'
EMAIL_REPLACEMENT = '[بريد محجوب]'
URL_REPLACEMENT = '[رابط محجوب]'

# Regex patterns for detecting contact information

# Phone numbers: Saudi format (05xxxxxxxx, +966xxxxxxxx) and general international
PHONE_PATTERN = re.compile(
    r'(?:'
    r'(?:\+?966[\s\-]?)?'       # Saudi country code (optional)
    r'0?5\d[\s\-]?\d{3}[\s\-]?\d{4}'  # Saudi mobile numbers 05xxxxxxxx
    r'|'
    r'(?:\+?\d{1,3}[\s\-]?)?'  # General international code (optional)
    r'\d{7,15}'                 # Any long number sequence (7-15 digits)
    r')'
)

# Email addresses
EMAIL_PATTERN = re.compile(
    r'[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}'
)

# External URLs (http/https/www)
URL_PATTERN = re.compile(
    r'(?:https?://|www\.)[^\s<>\"\'،\)\(]+'
)


def apply_contact_guard(text):
    """
    Apply the Contact Masking Filter to the given text.

    Scans the input for phone numbers, email addresses, and external URLs,
    replacing each detected occurrence with an appropriate Arabic-language
    placeholder.

    Args:
        text (str): The original message content.

    Returns:
        str: The filtered text with contact information masked.
    """
    if not text:
        return text

    # Filter emails first (before phone numbers to avoid partial overlap)
    text = EMAIL_PATTERN.sub(EMAIL_REPLACEMENT, text)
    # Filter URLs
    text = URL_PATTERN.sub(URL_REPLACEMENT, text)
    # Filter phone numbers
    text = PHONE_PATTERN.sub(PHONE_REPLACEMENT, text)

    return text
