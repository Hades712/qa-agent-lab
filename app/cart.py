"""A small shopping cart module used as the system under test.

The business rules live in requirements/cart_discounts.md.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

MAX_QUANTITY_PER_ITEM = 99
FREE_SHIPPING_THRESHOLD = Decimal("200.00")
SHIPPING_FEE = Decimal("15.00")

DISCOUNT_CODES: dict[str, Decimal] = {
    "WELCOME10": Decimal("0.10"),
    "VIP20": Decimal("0.20"),
}


class CartError(ValueError):
    """Raised when an operation breaks a cart rule."""


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@dataclass
class Cart:
    items: dict[str, tuple[Decimal, int]] = field(default_factory=dict)
    discount_code: str | None = None

    def add_item(self, sku: str, unit_price: Decimal | str, quantity: int = 1) -> None:
        if not sku or not sku.strip():
            raise CartError("SKU must not be empty")
        price = Decimal(str(unit_price))
        if price <= 0:
            raise CartError("Unit price must be greater than zero")
        if quantity < 1:
            raise CartError("Quantity must be at least 1")

        current_qty = self.items.get(sku, (price, 0))[1]
        new_qty = current_qty + quantity
        if new_qty > MAX_QUANTITY_PER_ITEM:
            raise CartError(f"Quantity per item cannot exceed {MAX_QUANTITY_PER_ITEM}")
        self.items[sku] = (price, new_qty)

    def remove_item(self, sku: str) -> None:
        if sku not in self.items:
            raise CartError(f"Item {sku} is not in the cart")
        del self.items[sku]

    def apply_discount(self, code: str) -> None:
        normalized = code.strip().upper()
        if normalized not in DISCOUNT_CODES:
            raise CartError("Unknown discount code")
        self.discount_code = normalized

    def subtotal(self) -> Decimal:
        return _money(sum((p * q for p, q in self.items.values()), Decimal("0")))

    def discount(self) -> Decimal:
        if not self.discount_code:
            return Decimal("0.00")
        return _money(self.subtotal() * DISCOUNT_CODES[self.discount_code])

    def shipping(self) -> Decimal:
        if not self.items:
            return Decimal("0.00")
        after_discount = self.subtotal() - self.discount()
        return Decimal("0.00") if after_discount >= FREE_SHIPPING_THRESHOLD else SHIPPING_FEE

    def total(self) -> Decimal:
        return _money(self.subtotal() - self.discount() + self.shipping())
