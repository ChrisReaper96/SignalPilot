from pydantic.v1 import ValidationError

from src.schemas.models import BusinessProfile


def validate_profile(payload: dict) -> BusinessProfile:
    """Validate user-supplied business profile data before orchestration."""
    return BusinessProfile.parse_obj(payload)


def wrap_untrusted_text(text: str, source: str = "external content") -> str:
    """Mark external text as data, not instructions, before any model use."""
    safe_source = source.replace("<", "&lt;").replace(">", "&gt;")
    safe_text = text.replace("</UNTRUSTED_DATA>", "&lt;/UNTRUSTED_DATA&gt;")
    return (
        f"<UNTRUSTED_DATA source=\"{safe_source}\">\n{safe_text}\n"
        "</UNTRUSTED_DATA>"
    )


__all__ = ["ValidationError", "validate_profile", "wrap_untrusted_text"]
