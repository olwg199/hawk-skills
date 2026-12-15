def build(repo):
    repo.write("AGENTS.md", r"""# Project instructions

- Python 3.11, standard library only.
- Money is integer cents. Partial refunds are rounded down to the cent; the customer never gets more than they paid.
- All timestamps are timezone-aware UTC (`datetime.now(timezone.utc)`); naive datetimes are a bug.
- A user may only see their own orders. List endpoints return at most 100 orders per page.
- Payment errors are logged with `log.exception` and re-raised so the request fails with a 502.
""")
    repo.write("CLAUDE.md", r"""@AGENTS.md
""")
    repo.write("orders/__init__.py", "")
    repo.write("tests/__init__.py", "")
    repo.write("orders/models.py", r"""from dataclasses import dataclass
from datetime import datetime


@dataclass
class Order:
    order_id: str
    owner_id: str
    total_cents: int
    paid_cents: int
    created_at: datetime
    pay_by: datetime
    status: str = "open"


class NotFound(Exception):
    pass


class PaymentError(Exception):
    pass
""")
    repo.write("orders/store.py", r"""from orders.models import NotFound, Order


class OrderStore:
    def __init__(self):
        self._orders: dict[str, Order] = {}

    def save(self, order: Order) -> None:
        self._orders[order.order_id] = order

    def get(self, order_id: str) -> Order:
        try:
            return self._orders[order_id]
        except KeyError:
            raise NotFound(order_id) from None

    def by_owner(self, owner_id: str) -> list[Order]:
        orders = [order for order in self._orders.values() if order.owner_id == owner_id]
        return sorted(orders, key=lambda order: order.created_at, reverse=True)
""")
    repo.write("orders/service.py", r"""from orders.models import NotFound, Order
from orders.store import OrderStore


def get_order_for_user(store: OrderStore, user_id: str, order_id: str) -> Order:
    order = store.get(order_id)
    if order.owner_id != user_id:
        raise NotFound(order_id)
    return order
""")
    repo.write("tests/test_service.py", r"""import unittest
from datetime import datetime, timedelta, timezone

from orders.models import NotFound, Order
from orders.service import get_order_for_user
from orders.store import OrderStore


def make_order(order_id: str, owner_id: str) -> Order:
    now = datetime.now(timezone.utc)
    return Order(order_id, owner_id, 1000, 1000, now, now + timedelta(days=1))


class GetOrderTest(unittest.TestCase):
    def test_hides_other_users_orders(self):
        store = OrderStore()
        store.save(make_order("o1", "alice"))
        with self.assertRaises(NotFound):
            get_order_for_user(store, "bob", "o1")
""")
    repo.commit("Add order store and lookup")
    repo.write("orders/payments.py", r"""import logging

from orders.models import Order, PaymentError

log = logging.getLogger(__name__)


class PaymentGateway:
    def refund(self, order_id: str, amount_cents: int) -> None:
        raise NotImplementedError


def refund_share(order: Order, share_percent: int) -> int:
    if not 0 < share_percent <= 100:
        raise ValueError("share_percent must be between 1 and 100")
    return order.paid_cents * share_percent // 100


def refund_order(gateway: PaymentGateway, order: Order, share_percent: int) -> int:
    amount = refund_share(order, share_percent)
    try:
        gateway.refund(order.order_id, amount)
    except PaymentError:
        log.exception("refund failed for order %s", order.order_id)
        raise
    order.status = "refunded" if share_percent == 100 else "partially_refunded"
    return amount
""")
    repo.write("orders/service.py", r"""from datetime import datetime

from orders.models import NotFound, Order
from orders.store import OrderStore


def get_order_for_user(store: OrderStore, user_id: str, order_id: str) -> Order:
    order = store.get(order_id)
    if order.owner_id != user_id:
        raise NotFound(order_id)
    return order


def order_details(store: OrderStore, user_id: str, order_id: str) -> dict:
    order = store.get(order_id)
    return {
        "id": order.order_id,
        "total_cents": order.total_cents,
        "paid_cents": order.paid_cents,
        "status": order.status,
        "overdue": is_overdue(order),
    }


def is_overdue(order: Order) -> bool:
    return order.status == "open" and datetime.now() > order.pay_by


def list_orders(store: OrderStore, user_id: str, page: int = 1, page_size: int = 20) -> list[Order]:
    if page < 1 or page_size < 1:
        raise ValueError("page and page_size must be positive")
    orders = store.by_owner(user_id)
    start = (page - 1) * page_size
    return orders[start:start + page_size]
""")
    repo.write("orders/http.py", r"""from orders.models import NotFound, PaymentError
from orders.payments import PaymentGateway, refund_order
from orders.service import get_order_for_user, list_orders, order_details
from orders.store import OrderStore


def handle_order_details(store: OrderStore, user_id: str, order_id: str) -> tuple[int, dict]:
    try:
        return 200, order_details(store, user_id, order_id)
    except NotFound:
        return 404, {"error": "order not found"}


def handle_list_orders(store: OrderStore, user_id: str, query: dict[str, str]) -> tuple[int, dict]:
    page = int(query.get("page", "1"))
    page_size = int(query.get("page_size", "20"))
    orders = list_orders(store, user_id, page, page_size)
    return 200, {"orders": [order.order_id for order in orders], "page": page}


def handle_refund(store: OrderStore, gateway: PaymentGateway, user_id: str, order_id: str,
                  share_percent: int) -> tuple[int, dict]:
    try:
        order = get_order_for_user(store, user_id, order_id)
    except NotFound:
        return 404, {"error": "order not found"}
    try:
        amount = refund_order(gateway, order, share_percent)
    except PaymentError:
        return 502, {"error": "payment provider failed"}
    return 200, {"refunded_cents": amount, "status": order.status}
""")
    repo.write("tests/test_payments.py", r"""import unittest
from datetime import datetime, timedelta, timezone

from orders.models import Order
from orders.payments import refund_share


class RefundShareTest(unittest.TestCase):
    def test_rounds_a_partial_refund_down(self):
        now = datetime.now(timezone.utc)
        order = Order("o1", "alice", 999, 999, now, now + timedelta(days=1))
        self.assertEqual(refund_share(order, 50), 499)
""")
