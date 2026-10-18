# Good and Bad Tests (pytest)

Examples use an order service; `FakePaymentGateway` and `FakeClock` are boundary fakes from [mocking.md](mocking.md). Red flags are listed under Anti-patterns in [SKILL.md](SKILL.md).

## Good

Real interfaces; fakes only at system boundaries.

```python
import pytest

from shop.orders import EmptyCartError, OrderService


@pytest.fixture
def service(tmp_path):
    """Real service, real temporary database, fake payment boundary."""
    return OrderService(
        db_path=tmp_path / "shop.db",
        payments=FakePaymentGateway(),
        clock=FakeClock("2026-01-01T12:00:00Z"),
    )


class TestCheckout:
    @pytest.mark.parametrize(
        ("quantities", "expected_total"),
        [
            pytest.param([1], 1000, id="single-item"),
            pytest.param([2, 3], 5000, id="several-items"),
        ],
    )
    def test_checkout_charges_cart_total(self, service, quantities, expected_total):
        cart = service.new_cart()
        for qty in quantities:
            service.add_item(cart.id, sku="BOOK-1", unit_price=1000, quantity=qty)

        order = service.checkout(cart.id)

        assert order.total == expected_total  # literal from the spec, not recomputed

    # RED: start here. Run: pytest tests/test_orders.py::TestCheckout::test_checkout_rejects_empty_cart -x
    # Expected: "DID NOT RAISE EmptyCartError" (or ImportError for the new name only).
    # A fixture error or typo is not red; fix the test first.
    def test_checkout_rejects_empty_cart(self, service):
        cart = service.new_cart()

        with pytest.raises(EmptyCartError, match="empty"):
            service.checkout(cart.id)

    # GOOD: verifies storage through the interface, not raw SQL
    def test_checked_out_order_is_retrievable(self, service):
        cart = service.new_cart()
        service.add_item(cart.id, sku="BOOK-1", unit_price=1000, quantity=1)

        order = service.checkout(cart.id)

        assert service.get_order(order.id).status == "paid"


# GREEN for the red test: minimal change in shop/orders.py, nothing more.
def checkout(self, cart_id: int) -> Order:
    cart = self._carts.get(cart_id)
    if not cart.items:
        raise EmptyCartError(f"cart {cart_id} is empty")
    ...
```

Async: same with `pytest-asyncio`; with `asyncio_mode = "auto"` in `pyproject.toml` the marker is not needed.

```python
@pytest.mark.asyncio
async def test_handler_replies_with_order_status(bot, sent_messages):
    await bot.handle_update(text_update("/status 42"))

    assert sent_messages[-1].text == "Order 42: paid"
```

Traits:

- Asserts what callers see: return values, raised errors, replies, stored records read back through the interface, outgoing HTTP payloads.
- Public API only; survives internal refactors.
- Name says WHAT: `test_<observable_behavior>`.
- Related cases in a class; variations via `parametrize` with `id`s.
- One logical assertion; arrange / act / assert split by blank lines.

## Bad

```python
from unittest import mock

# BAD: mocks the code under test; asserts a value the test set
def test_total():
    service = mock.Mock()
    service.total.return_value = 5
    assert service.total() == 5

# BAD: patches an internal helper and asserts call shape
def test_checkout_calls_pricing(service):
    with mock.patch("shop.orders._price_items", return_value=1000) as price:
        service.checkout(cart_id=1)
    price.assert_called_once_with([...])

# BAD: bypasses the interface to verify (see test_checked_out_order_is_retrievable)
def test_checkout_saves_row(service, db):
    service.checkout(cart_id=1)
    row = db.execute("SELECT status FROM orders WHERE cart_id = 1").fetchone()
    assert row is not None

# BAD: tautological, expected value computed like the code
def test_total_sums_line_items():
    items = [Item(price=10), Item(price=5)]
    expected = sum(i.price for i in items)
    assert calculate_total(items) == expected

# GOOD: independent known literal
def test_total_sums_line_items():
    assert calculate_total([Item(price=10), Item(price=5)]) == 15

# BAD: cannot fail. Passes for any exception, e.g. a TypeError from a typo
with pytest.raises(Exception):
    service.checkout(cart.id)

# BAD: cannot fail. An Order is always truthy
assert service.checkout(cart.id)
```
