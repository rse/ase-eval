"""Mapping of payees to categories."""

OTHER = "other"

CATEGORIES = {
    "groceries":     ( "REWE", "EDEKA", "ALDI" ),
    "travel":        ( "BAHN", "UBER", "LUFTHANSA" ),
    "subscriptions": ( "NETFLIX", "SPOTIFY" )
}


def categorize(payee: str) -> str:
    """Determine the category of a payee by case-insensitive substring."""
    for category, names in CATEGORIES.items():
        if any(name in payee.upper() for name in names):
            return category
    return OTHER
