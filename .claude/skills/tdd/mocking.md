# When to Mock

Fake only at **system boundaries**; never your own classes, modules, functions, internal collaborators or anything you control.

| Boundary | Approach |
|---|---|
| External HTTP APIs (payments, email, LLM providers, chat platforms) | Inject the client; `httpx.MockTransport` or `respx` |
| Time | Inject a clock (callable or small class); no `datetime.now()`/`time.time()` in domain logic. `time-machine`/`freezegun` only for code you cannot change |
| Randomness, IDs | Inject `random.Random(seed)` or an ID factory; do not patch `uuid.uuid4` |
| Database | Prefer a real test DB (SQLite in `tmp_path`, test container); fake only when impractical |
| File system | Prefer real `tmp_path` |
| Environment variables | `monkeypatch.setenv` |

## Fakes over `Mock`

A fake is a small working in-memory implementation of the boundary interface. It records what happened; tests assert on that record as observable output (e.g. the payload sent). `Mock()` accepts any call or attribute, so typos and interface changes still pass.

```python
from typing import Protocol


class PaymentGateway(Protocol):
    def charge(self, amount_cents: int, token: str) -> str: ...


class FakePaymentGateway:
    """In-memory gateway; records charges and can simulate a decline."""

    def __init__(self, decline: bool = False) -> None:
        self.charges: list[tuple[int, str]] = []
        self.decline = decline

    def charge(self, amount_cents: int, token: str) -> str:
        if self.decline:
            raise PaymentDeclined("card declined")
        self.charges.append((amount_cents, token))
        return f"ch_{len(self.charges)}"
```

Put shared fakes in `tests/conftest.py` or `tests/fakes.py`, exposed via fixtures.

If you must use `unittest.mock`: `mock.create_autospec(RealClass, spec_set=True, instance=True)`, so wrong names and signatures fail. Patch the name where it is looked up, not where it is defined.

HTTP: serve canned responses and assert on the request sent.

```python
import json

import httpx


def test_charge_sends_amount_in_cents():
    sent: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200, json={"id": "ch_1"})

    client = httpx.Client(transport=httpx.MockTransport(handler), base_url="https://pay.test")
    StripeGateway(client).charge(1500, token="tok_1")

    assert json.loads(sent[0].content) == {"amount": 1500, "source": "tok_1"}
```

## Designing for mockability

**1. Dependency injection**: pass external dependencies in; do not create them inside.

```python
# Easy to fake
def process_payment(order: Order, payments: PaymentGateway) -> str:
    return payments.charge(order.total_cents, order.payment_token)


# Hard to fake
def process_payment(order: Order) -> str:
    client = StripeClient(os.environ["STRIPE_KEY"])
    return client.charge(order.total_cents, order.payment_token)
```

**2. SDK-style interfaces over generic fetchers**: one method per external operation, so each fake method has one return shape, test setup has no conditional logic, a test shows which operations it uses, and each operation is type-checked.

```python
# GOOD: each method is independently fakeable
class UsersApi(Protocol):
    def get_user(self, user_id: int) -> User: ...
    def get_orders(self, user_id: int) -> list[Order]: ...
    def create_order(self, data: NewOrder) -> Order: ...


# BAD: the fake needs conditional logic on the endpoint
class Api(Protocol):
    def request(self, method: str, path: str, body: dict | None = None) -> dict: ...
```
