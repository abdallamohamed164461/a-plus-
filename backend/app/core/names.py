"""English name validation and doctor display formatting."""


def canonical_doctor_name(value: str) -> str:
    """Returns a doctor name without a display title for database storage."""
    name = value.strip()
    if name[:3].casefold() == "dr.":
        name = name[3:].strip()
    return name


def doctor_display_name(value: str) -> str:
    """Formats a stored doctor name with exactly one English title."""
    return f"Dr. {canonical_doctor_name(value)}"
