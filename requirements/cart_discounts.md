# User story: cart totals and discount codes

As a shopper, I want the cart to calculate my total with discounts and shipping,
so that I know exactly what I will pay before checkout.

## Acceptance criteria

1. A shopper can add an item with a SKU, a unit price and a quantity.
2. The SKU must not be empty, the unit price must be greater than zero and the quantity must be at least 1.
3. Adding the same SKU again increases its quantity.
4. The quantity of a single item cannot exceed 99.
5. A shopper can remove an item that is in the cart.
6. Valid discount codes are WELCOME10 (10% off) and VIP20 (20% off). Codes are not case sensitive.
7. An unknown discount code is rejected and the cart stays unchanged.
8. Shipping costs 15.00. It is free when the subtotal after discount is 200.00 or more.
9. An empty cart costs 0.00, including shipping.
10. All amounts are rounded to 2 decimal places (half up).
