"""Ingredient string parsing using ingredient-parser-nlp."""

import logging
import re
from fractions import Fraction

from ingredient_parser import parse_ingredient

from app.models import ParsedIngredient, Recipe

logger = logging.getLogger(__name__)


def enrich_recipe(recipe: Recipe) -> Recipe:
    """Parse raw ingredient strings into structured data."""
    recipe.parsed_ingredients = [_parse_single(raw) for raw in recipe.ingredients]
    return recipe


def _parse_single(raw: str) -> ParsedIngredient:
    """Parse a single ingredient string, falling back to raw on failure."""
    try:
        result = parse_ingredient(raw)
        amt = _find_primary_amount(result)
        return ParsedIngredient(
            raw=raw,
            amount=_extract_amount(amt),
            amount_max=_extract_amount_max(amt),
            unit=_extract_unit(amt),
            name=_extract_name(result),
            preparation=_extract_text(result.preparation),
            comment=_extract_text(result.comment),
        )
    # the NLP parser can raise arbitrary errors on odd input
    except Exception:  # noqa: BLE001
        logger.debug("Failed to parse ingredient: %s", raw)
        return ParsedIngredient(raw=raw, name=raw)


def _find_primary_amount(result):
    """Return the amount entry to use for display and scaling.

    The NLP parser gives modifier words before the quantity an implied quantity
    of 1, e.g. "Heaping 1/3 cup" yields "1 Heaping" and "1/3 cup". Prefer
    entries whose quantity is written in the sentence, falling back to the first
    entry so that genuinely implicit amounts like "pinch salt" are kept.
    """
    amounts = [a for a in result.amount if a.quantity not in ("", None)]
    if not amounts:
        return None
    explicit = [a for a in amounts if not _is_implied_quantity(a, result.sentence)]
    return (explicit or amounts)[0]


_NUMBER = r"[\d½⅓⅔¼¾⅕⅖⅗⅘⅙⅚⅛⅜⅝⅞]\S*\s*"


def _is_implied_quantity(amt, sentence: str) -> bool:
    """Check whether a unit appears in the sentence without a number before it."""
    if not isinstance(amt.unit, str) or not amt.unit:
        return False
    return not re.search(_NUMBER + re.escape(amt.unit), sentence, re.IGNORECASE)


def _extract_amount(amt) -> float | None:
    """Extract primary quantity as float."""
    if amt is None:
        return None
    return _fraction_to_float(amt.quantity)


def _extract_amount_max(amt) -> float | None:
    """Extract max quantity for ranges (e.g., '2-3 cloves')."""
    if amt is None or not amt.RANGE:
        return None
    return _fraction_to_float(amt.quantity_max)


def _extract_unit(amt) -> str | None:
    """Extract unit as a plain string."""
    if amt is None or not amt.unit:
        return None
    return str(amt.unit)


def _extract_name(result) -> str:
    """Join ingredient name parts (handles 'salt and pepper')."""
    if not result.name:
        return ""
    return " and ".join(part.text for part in result.name)


def _extract_text(field) -> str | None:
    """Extract text from an optional IngredientText field."""
    if field is None:
        return None
    return field.text


def _fraction_to_float(value: Fraction | int | float) -> float:
    return float(value)
