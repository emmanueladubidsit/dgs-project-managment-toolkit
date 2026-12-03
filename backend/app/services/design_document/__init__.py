"""Page spec, component registry, validation and starters (ADR 0017, slice 2b)."""

from app.services.design_document.schema import components_schema
from app.services.design_document.spec import (
    MAX_SPEC_BYTES,
    is_too_large,
    normalise,
    validate_spec,
)
from app.services.design_document.starters import get_starter, list_starters

__all__ = [
    "MAX_SPEC_BYTES",
    "components_schema",
    "get_starter",
    "is_too_large",
    "list_starters",
    "normalise",
    "validate_spec",
]
