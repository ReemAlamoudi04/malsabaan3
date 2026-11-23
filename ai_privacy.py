"""No AI provider is configured. All outbound AI processing is blocked.

A future adapter must verify timestamped, provider/purpose-specific consent,
minimize/redact content, obtain human review for free-text identifiers, verify
contractual retention/training controls and destination region, then implement
an audited transport. `store=False` alone would NOT guarantee zero retention.
Never put uploaded legal documents through an AI API using this placeholder.
"""
import re
import unicodedata

class AIProcessingDisabled(RuntimeError):
    pass


def redact_identifiers(text, known_names=()):
    """Defense in depth only: not a guarantee that free text is anonymous."""
    value = unicodedata.normalize('NFKC', text)
    value = ''.join(str(unicodedata.digit(c)) if c.isdigit() else c for c in value)
    value = re.sub(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}', '[EMAIL]', value)
    value = re.sub(r'(?<!\w)(?:\+?966[\s-]*|0)?5(?:[\s-]*\d){8}(?!\d)', '[PHONE]', value)
    value = re.sub(r'(?<!\d)[12]\d{9}(?!\d)', '[NATIONAL_ID]', value)
    for name in sorted((n for n in known_names if n), key=len, reverse=True):
        value = re.sub(re.escape(name), '[NAME]', value, flags=re.IGNORECASE)
    return value


def send_to_ai(*args, **kwargs):
    # No HTTP client, SDK, endpoint or provider credentials exist in this module.
    raise AIProcessingDisabled('AI transfers disabled: provider, region, consent and retention controls are not approved.')
