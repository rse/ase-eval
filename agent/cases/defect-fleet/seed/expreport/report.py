"""Aggregation of the transactions and formatting of the report."""

from collections.abc import Iterable
from decimal import Decimal

from expreport.categories import OTHER, categorize
from expreport.convert import round_cents
from expreport.parse import Transaction


def build_report(entries: Iterable[tuple[Transaction, Decimal]], month: str | None = None,
                 budget: dict[str, Decimal] | None = None) -> str:
    """Build the report of transactions, each given with its amount in EUR."""
    seen     = set()
    dates    = []
    spend    = {}
    expenses = False
    for transaction, eur in entries:
        if month is not None and transaction.date.isoformat()[:7] != month:
            continue
        key = transaction._replace(payee=transaction.payee.strip())
        if key in seen:
            continue
        seen.add(key)

        # income and zero amounts are neither an expense nor a refund
        category = categorize(transaction.payee)
        if transaction.amount == 0 or (transaction.amount > 0 and category == OTHER):
            continue
        if transaction.amount < 0:
            expenses = True
        dates.append(transaction.date)
        spend[category] = spend.get(category, Decimal(0)) - eur
    if not expenses:
        return "no expenses"

    period = month if month is not None else f"{min(dates).isoformat()} to {max(dates).isoformat()}"
    lines  = [ f"Expenses {period}" ]
    for category, amount in sorted(spend.items(), key=lambda item: (-item[1], item[0])):
        if amount == 0:
            continue
        line = f"{category}  {amount:.2f}"
        if budget is not None and category in budget and amount > budget[category]:
            line += f"  OVER by {round_cents(amount - budget[category])}"
        lines.append(line)
    lines.append(f"TOTAL  {sum(spend.values()):.2f}")
    return "\n".join(lines)
