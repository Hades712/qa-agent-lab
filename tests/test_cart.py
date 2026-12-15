from decimal import Decimal

import pytest

from app.cart import MAX_QUANTITY_PER_ITEM, Cart, CartError


@pytest.fixture
def cart() -> Cart:
    return Cart()


def test_empty_cart_costs_nothing(cart):
    assert cart.total() == Decimal("0.00")
    assert cart.shipping() == Decimal("0.00")


def test_add_item_and_subtotal(cart):
    cart.add_item("SKU-1", "19.99", 2)
    assert cart.subtotal() == Decimal("39.98")


def test_adding_same_sku_increases_quantity(cart):
    cart.add_item("SKU-1", "10.00", 1)
    cart.add_item("SKU-1", "10.00", 2)
    assert cart.items["SKU-1"][1] == 3


@pytest.mark.parametrize("sku", ["", "   "])
def test_empty_sku_is_rejected(cart, sku):
    with pytest.raises(CartError):
        cart.add_item(sku, "10.00")


@pytest.mark.parametrize("price", ["0", "-1.00"])
def test_non_positive_price_is_rejected(cart, price):
    with pytest.raises(CartError):
        cart.add_item("SKU-1", price)


def test_zero_quantity_is_rejected(cart):
    with pytest.raises(CartError):
        cart.add_item("SKU-1", "10.00", 0)


def test_quantity_boundary_at_limit_is_allowed(cart):
    cart.add_item("SKU-1", "1.00", MAX_QUANTITY_PER_ITEM)
    assert cart.items["SKU-1"][1] == MAX_QUANTITY_PER_ITEM


def test_quantity_boundary_above_limit_is_rejected(cart):
    cart.add_item("SKU-1", "1.00", MAX_QUANTITY_PER_ITEM)
    with pytest.raises(CartError):
        cart.add_item("SKU-1", "1.00", 1)


def test_remove_item(cart):
    cart.add_item("SKU-1", "10.00")
    cart.remove_item("SKU-1")
    assert cart.items == {}


def test_remove_missing_item_is_rejected(cart):
    with pytest.raises(CartError):
        cart.remove_item("NOPE")


@pytest.mark.parametrize("code,expected", [("WELCOME10", "10.00"), ("vip20", "20.00")])
def test_discount_codes_case_insensitive(cart, code, expected):
    cart.add_item("SKU-1", "100.00")
    cart.apply_discount(code)
    assert cart.discount() == Decimal(expected)


def test_unknown_code_is_rejected_and_cart_unchanged(cart):
    cart.add_item("SKU-1", "100.00")
    with pytest.raises(CartError):
        cart.apply_discount("FREEMONEY")
    assert cart.discount_code is None
    assert cart.total() == Decimal("115.00")


@pytest.mark.parametrize(
    "price,expected_shipping",
    [("199.99", "15.00"), ("200.00", "0.00"), ("200.01", "0.00")],
)
def test_free_shipping_boundary(cart, price, expected_shipping):
    cart.add_item("SKU-1", price)
    assert cart.shipping() == Decimal(expected_shipping)


def test_free_shipping_uses_subtotal_after_discount(cart):
    cart.add_item("SKU-1", "210.00")
    cart.apply_discount("WELCOME10")  # 210 - 21 = 189, below threshold
    assert cart.shipping() == Decimal("15.00")
    assert cart.total() == Decimal("204.00")


def test_rounding_half_up(cart):
    cart.add_item("SKU-1", "0.125", 1)
    assert cart.subtotal() == Decimal("0.13")
