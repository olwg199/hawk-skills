def build(repo):
    repo.write("AGENTS.md", r"""# Project instructions

- `backend/`: Python 3.11, standard library only (`sqlite3`). Run `python -m unittest discover -s backend/tests -t .`.
- `frontend/`: React with TypeScript.
- Money is integer cents everywhere after migration 002: the database, the API (`priceCents`, `totalCents`) and the
  frontend types. Format cents for display only with `formatCents` in `frontend/src/format.ts`.
- Migrations in `backend/migrations/` run in file-name order and are never edited after they ship.
""")
    repo.write("CLAUDE.md", r"""@AGENTS.md
""")
    repo.write("backend/__init__.py", "")
    repo.write("backend/catalog/__init__.py", "")
    repo.write("backend/tests/__init__.py", "")
    repo.write("backend/db.py", r"""import sqlite3
from pathlib import Path

MIGRATIONS_DIR = Path(__file__).parent / "migrations"


def connect(path: str) -> sqlite3.Connection:
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    return connection


def apply_migrations(connection: sqlite3.Connection) -> None:
    connection.execute("CREATE TABLE IF NOT EXISTS applied_migrations (name TEXT PRIMARY KEY)")
    applied = {row["name"] for row in connection.execute("SELECT name FROM applied_migrations")}
    for script in sorted(MIGRATIONS_DIR.glob("*.sql")):
        if script.name not in applied:
            connection.executescript(script.read_text())
            connection.execute("INSERT INTO applied_migrations (name) VALUES (?)", (script.name,))
    connection.commit()
""")
    repo.write("backend/migrations/001_init.sql", r"""CREATE TABLE products (
    product_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    price REAL NOT NULL,
    stock INTEGER NOT NULL DEFAULT 0
);
""")
    repo.write("backend/catalog/models.py", r"""from dataclasses import dataclass


@dataclass(frozen=True)
class Product:
    product_id: int
    name: str
    price: float
    stock: int
""")
    repo.write("backend/catalog/repository.py", r"""import sqlite3

from backend.catalog.models import Product


def _product(row: sqlite3.Row) -> Product:
    return Product(row["product_id"], row["name"], row["price"], row["stock"])


def list_products(connection: sqlite3.Connection) -> list[Product]:
    rows = connection.execute("SELECT product_id, name, price, stock FROM products ORDER BY name")
    return [_product(row) for row in rows]


def get_product(connection: sqlite3.Connection, product_id: int) -> Product | None:
    row = connection.execute(
        "SELECT product_id, name, price, stock FROM products WHERE product_id = ?", (product_id,)
    ).fetchone()
    return _product(row) if row else None
""")
    repo.write("backend/catalog/api.py", r"""import sqlite3

from backend.catalog.models import Product
from backend.catalog.repository import get_product, list_products


def product_json(product: Product) -> dict:
    return {"id": product.product_id, "name": product.name, "price": product.price, "stock": product.stock}


def handle_list_products(connection: sqlite3.Connection) -> tuple[int, dict]:
    return 200, {"products": [product_json(product) for product in list_products(connection)]}


def handle_get_product(connection: sqlite3.Connection, product_id: int) -> tuple[int, dict]:
    product = get_product(connection, product_id)
    if product is None:
        return 404, {"error": "product not found"}
    return 200, {"product": product_json(product)}
""")
    repo.write("backend/tests/test_catalog.py", r"""import unittest

from backend.catalog.api import handle_get_product, handle_list_products
from backend.db import apply_migrations, connect


class CatalogApiTest(unittest.TestCase):
    def setUp(self):
        self.connection = connect(":memory:")
        apply_migrations(self.connection)
        self.connection.execute("INSERT INTO products (product_id, name, price, stock) VALUES (1, 'Lamp', 19.99, 4)")

    def test_lists_products(self):
        status, body = handle_list_products(self.connection)
        self.assertEqual(status, 200)
        self.assertEqual(body["products"][0]["name"], "Lamp")

    def test_unknown_product_is_not_found(self):
        self.assertEqual(handle_get_product(self.connection, 99)[0], 404)
""")
    repo.write("frontend/package.json", r"""{ "name": "shop-frontend", "private": true, "dependencies": { "react": "19.0.0" } }
""")
    repo.write("frontend/src/api/types.ts", r"""export interface Product {
  id: number;
  name: string;
  price: number;
  stock: number;
}
""")
    repo.write("frontend/src/api/client.ts", r"""import type { Product } from './types';

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(path);
  if (!response.ok) {
    throw new Error(`${path} failed with ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export async function fetchProducts(): Promise<Product[]> {
  const body = await getJson<{ products: Product[] }>('/api/products');
  return body.products;
}
""")
    repo.write("frontend/src/format.ts", r"""export function formatPrice(dollars: number): string {
  return `$${dollars.toFixed(2)}`;
}
""")
    repo.write("frontend/src/components/ProductCard.tsx", r"""import React from 'react';
import type { Product } from '../api/types';
import { formatPrice } from '../format';

export function ProductCard({ product }: { product: Product }) {
  return (
    <article className="product-card">
      <h3>{product.name}</h3>
      <p className="price">{formatPrice(product.price)}</p>
      <p className="stock">{product.stock > 0 ? `${product.stock} in stock` : 'Sold out'}</p>
    </article>
  );
}
""")
    repo.write("frontend/src/screens/CatalogScreen.tsx", r"""import React, { useEffect, useState } from 'react';
import { fetchProducts } from '../api/client';
import type { Product } from '../api/types';
import { ProductCard } from '../components/ProductCard';

export function CatalogScreen() {
  const [products, setProducts] = useState<Product[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchProducts().then(setProducts, (reason: Error) => setError(reason.message));
  }, []);

  if (error) {
    return <p role="alert">{error}</p>;
  }
  return (
    <section className="catalog">
      {products.map((product) => (
        <ProductCard key={product.id} product={product} />
      ))}
    </section>
  );
}
""")
    repo.commit("Add catalog backend and frontend")
    repo.write("backend/cart/__init__.py", "")
    repo.write("backend/migrations/002_price_cents.sql", r"""ALTER TABLE products ADD COLUMN price_cents INTEGER NOT NULL DEFAULT 0;
UPDATE products SET price_cents = CAST(ROUND(price * 100) AS INTEGER);
ALTER TABLE products DROP COLUMN price;

CREATE TABLE cart_lines (
    cart_id TEXT NOT NULL,
    product_id INTEGER NOT NULL REFERENCES products (product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (cart_id, product_id)
);
""")
    repo.write("backend/catalog/models.py", r"""from dataclasses import dataclass


@dataclass(frozen=True)
class Product:
    product_id: int
    name: str
    price_cents: int
    stock: int
""")
    repo.write("backend/catalog/repository.py", r"""import sqlite3

from backend.catalog.models import Product


def _product(row: sqlite3.Row) -> Product:
    return Product(row["product_id"], row["name"], row["price_cents"], row["stock"])


def list_products(connection: sqlite3.Connection) -> list[Product]:
    rows = connection.execute("SELECT product_id, name, price_cents, stock FROM products ORDER BY name")
    return [_product(row) for row in rows]


def get_product(connection: sqlite3.Connection, product_id: int) -> Product | None:
    row = connection.execute(
        "SELECT product_id, name, price_cents, stock FROM products WHERE product_id = ?", (product_id,)
    ).fetchone()
    return _product(row) if row else None
""")
    repo.write("backend/catalog/api.py", r"""import sqlite3

from backend.catalog.models import Product
from backend.catalog.repository import get_product, list_products


def product_json(product: Product) -> dict:
    return {
        "id": product.product_id,
        "name": product.name,
        "priceCents": product.price_cents,
        "stock": product.stock,
    }


def handle_list_products(connection: sqlite3.Connection) -> tuple[int, dict]:
    return 200, {"products": [product_json(product) for product in list_products(connection)]}


def handle_get_product(connection: sqlite3.Connection, product_id: int) -> tuple[int, dict]:
    product = get_product(connection, product_id)
    if product is None:
        return 404, {"error": "product not found"}
    return 200, {"product": product_json(product)}
""")
    repo.write("backend/cart/models.py", r"""from dataclasses import dataclass


@dataclass(frozen=True)
class CartLine:
    product_id: int
    name: str
    unit_price_cents: int
    quantity: int

    @property
    def line_total_cents(self) -> int:
        return self.unit_price_cents * self.quantity


@dataclass(frozen=True)
class Cart:
    cart_id: str
    lines: list[CartLine]

    @property
    def total_cents(self) -> int:
        return sum(line.line_total_cents for line in self.lines)
""")
    repo.write("backend/cart/service.py", r'''import sqlite3

from backend.cart.models import Cart, CartLine
from backend.catalog.repository import get_product


class CartError(Exception):
    pass


def load_cart(connection: sqlite3.Connection, cart_id: str) -> Cart:
    rows = connection.execute(
        """
        SELECT cart_lines.product_id, products.name, products.price_cents, cart_lines.quantity
        FROM cart_lines JOIN products ON products.product_id = cart_lines.product_id
        WHERE cart_lines.cart_id = ?
        ORDER BY products.name
        """,
        (cart_id,),
    )
    lines = [CartLine(row["product_id"], row["name"], row["price_cents"], row["quantity"]) for row in rows]
    return Cart(cart_id, lines)


def set_quantity(connection: sqlite3.Connection, cart_id: str, product_id: int, quantity: int) -> Cart:
    product = get_product(connection, product_id)
    if product is None:
        raise CartError("product not found")
    if quantity < 0:
        raise CartError("quantity must not be negative")
    if quantity > product.stock:
        raise CartError(f"only {product.stock} in stock")
    if quantity == 0:
        connection.execute("DELETE FROM cart_lines WHERE cart_id = ? AND product_id = ?", (cart_id, product_id))
    else:
        connection.execute(
            """
            INSERT INTO cart_lines (cart_id, product_id, quantity) VALUES (?, ?, ?)
            ON CONFLICT (cart_id, product_id) DO UPDATE SET quantity = excluded.quantity
            """,
            (cart_id, product_id, quantity),
        )
    connection.commit()
    return load_cart(connection, cart_id)


def add_item(connection: sqlite3.Connection, cart_id: str, product_id: int) -> Cart:
    current = {line.product_id: line.quantity for line in load_cart(connection, cart_id).lines}
    return set_quantity(connection, cart_id, product_id, current.get(product_id, 0) + 1)
''')
    repo.write("backend/cart/api.py", r"""import sqlite3

from backend.cart.models import Cart
from backend.cart.service import CartError, add_item, load_cart, set_quantity


def cart_json(cart: Cart) -> dict:
    return {
        "id": cart.cart_id,
        "lines": [
            {
                "productId": line.product_id,
                "name": line.name,
                "unitPriceCents": line.unit_price_cents,
                "quantity": line.quantity,
                "lineTotalCents": line.line_total_cents,
            }
            for line in cart.lines
        ],
        "totalCents": cart.total_cents,
    }


def handle_get_cart(connection: sqlite3.Connection, cart_id: str) -> tuple[int, dict]:
    return 200, {"cart": cart_json(load_cart(connection, cart_id))}


def handle_add_item(connection: sqlite3.Connection, cart_id: str, product_id: int) -> tuple[int, dict]:
    try:
        return 200, {"cart": cart_json(add_item(connection, cart_id, product_id))}
    except CartError as error:
        return 400, {"error": str(error)}


def handle_set_quantity(connection: sqlite3.Connection, cart_id: str, product_id: int, quantity: int) -> tuple[int, dict]:
    try:
        return 200, {"cart": cart_json(set_quantity(connection, cart_id, product_id, quantity))}
    except CartError as error:
        return 400, {"error": str(error)}
""")
    repo.write("backend/tests/test_catalog.py", r"""import unittest

from backend.catalog.api import handle_get_product, handle_list_products
from backend.db import apply_migrations, connect


class CatalogApiTest(unittest.TestCase):
    def setUp(self):
        self.connection = connect(":memory:")
        apply_migrations(self.connection)
        self.connection.execute("INSERT INTO products (product_id, name, price_cents, stock) VALUES (1, 'Lamp', 1999, 4)")

    def test_lists_products_with_prices_in_cents(self):
        status, body = handle_list_products(self.connection)
        self.assertEqual(status, 200)
        self.assertEqual(body["products"][0]["priceCents"], 1999)

    def test_unknown_product_is_not_found(self):
        self.assertEqual(handle_get_product(self.connection, 99)[0], 404)
""")
    repo.write("backend/tests/test_cart.py", r"""import unittest

from backend.cart.api import handle_add_item, handle_get_cart, handle_set_quantity
from backend.db import MIGRATIONS_DIR, apply_migrations, connect


class CartApiTest(unittest.TestCase):
    def setUp(self):
        self.connection = connect(":memory:")
        apply_migrations(self.connection)
        self.connection.execute("INSERT INTO products (product_id, name, price_cents, stock) VALUES (1, 'Lamp', 1999, 2)")
        self.connection.execute("INSERT INTO products (product_id, name, price_cents, stock) VALUES (2, 'Bulb', 350, 10)")

    def test_adding_twice_increases_the_quantity(self):
        handle_add_item(self.connection, "c1", 1)
        status, body = handle_add_item(self.connection, "c1", 1)
        self.assertEqual(status, 200)
        self.assertEqual(body["cart"]["lines"][0]["quantity"], 2)

    def test_total_is_in_cents(self):
        handle_add_item(self.connection, "c1", 1)
        handle_set_quantity(self.connection, "c1", 2, 3)
        self.assertEqual(handle_get_cart(self.connection, "c1")[1]["cart"]["totalCents"], 1999 + 3 * 350)

    def test_cannot_add_more_than_the_stock(self):
        handle_set_quantity(self.connection, "c1", 1, 2)
        status, body = handle_add_item(self.connection, "c1", 1)
        self.assertEqual(status, 400)
        self.assertIn("in stock", body["error"])

    def test_quantity_zero_removes_the_line(self):
        handle_add_item(self.connection, "c1", 2)
        handle_set_quantity(self.connection, "c1", 2, 0)
        self.assertEqual(handle_get_cart(self.connection, "c1")[1]["cart"]["lines"], [])


class PriceMigrationTest(unittest.TestCase):
    def test_existing_prices_become_cents(self):
        connection = connect(":memory:")
        connection.executescript((MIGRATIONS_DIR / "001_init.sql").read_text())
        connection.execute("INSERT INTO products (product_id, name, price, stock) VALUES (1, 'Lamp', 19.99, 4)")
        connection.execute("CREATE TABLE applied_migrations (name TEXT PRIMARY KEY)")
        connection.execute("INSERT INTO applied_migrations (name) VALUES ('001_init.sql')")
        apply_migrations(connection)
        self.assertEqual(connection.execute("SELECT price_cents FROM products").fetchone()[0], 1999)
""")
    repo.write("frontend/src/api/types.ts", r"""export interface Product {
  id: number;
  name: string;
  priceCents: number;
  stock: number;
}

export interface CartLine {
  productId: number;
  name: string;
  unitPriceCents: number;
  quantity: number;
  lineTotalCents: number;
}

export interface Cart {
  id: string;
  lines: CartLine[];
  totalCents: number;
}
""")
    repo.write("frontend/src/api/client.ts", r"""import type { Cart, Product } from './types';

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.error ?? `${path} failed with ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export async function fetchProducts(): Promise<Product[]> {
  const body = await requestJson<{ products: Product[] }>('/api/products');
  return body.products;
}

export async function fetchCart(cartId: string): Promise<Cart> {
  const body = await requestJson<{ cart: Cart }>(`/api/carts/${encodeURIComponent(cartId)}`);
  return body.cart;
}

export async function addToCart(cartId: string, productId: number): Promise<Cart> {
  const body = await requestJson<{ cart: Cart }>(`/api/carts/${encodeURIComponent(cartId)}/items`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ productId }),
  });
  return body.cart;
}

export async function setCartQuantity(cartId: string, productId: number, quantity: number): Promise<Cart> {
  const body = await requestJson<{ cart: Cart }>(
    `/api/carts/${encodeURIComponent(cartId)}/items/${productId}`,
    {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ quantity }),
    },
  );
  return body.cart;
}
""")
    repo.write("frontend/src/format.ts", r"""export function formatPrice(dollars: number): string {
  return `$${dollars.toFixed(2)}`;
}

export function formatCents(cents: number): string {
  return formatPrice(cents / 100);
}
""")
    repo.write("frontend/src/components/ProductCard.tsx", r"""import React from 'react';
import type { Product } from '../api/types';
import { formatPrice } from '../format';

interface ProductCardProps {
  product: Product;
  onAdd: (product: Product) => void;
  adding: boolean;
}

export function ProductCard({ product, onAdd, adding }: ProductCardProps) {
  const soldOut = product.stock === 0;
  return (
    <article className="product-card">
      <h3>{product.name}</h3>
      <p className="price">{formatPrice(product.priceCents)}</p>
      <p className="stock">{soldOut ? 'Sold out' : `${product.stock} in stock`}</p>
      <button type="button" disabled={soldOut || adding} onClick={() => onAdd(product)}>
        {adding ? 'Adding…' : 'Add to cart'}
      </button>
    </article>
  );
}
""")
    repo.write("frontend/src/screens/CatalogScreen.tsx", r"""import React, { useEffect, useState } from 'react';
import { addToCart, fetchProducts } from '../api/client';
import type { Product } from '../api/types';
import { ProductCard } from '../components/ProductCard';

export function CatalogScreen({ cartId, onCartChanged }: { cartId: string; onCartChanged: () => void }) {
  const [products, setProducts] = useState<Product[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [addingId, setAddingId] = useState<number | null>(null);

  useEffect(() => {
    fetchProducts().then(setProducts, (reason: Error) => setError(reason.message));
  }, []);

  async function handleAdd(product: Product) {
    setAddingId(product.id);
    try {
      await addToCart(cartId, product.id);
      onCartChanged();
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setAddingId(null);
    }
  }

  return (
    <section className="catalog">
      {error && <p role="alert">{error}</p>}
      {products.map((product) => (
        <ProductCard key={product.id} product={product} onAdd={handleAdd} adding={addingId === product.id} />
      ))}
    </section>
  );
}
""")
    repo.write("frontend/src/screens/CartScreen.tsx", r"""import React, { useEffect, useState } from 'react';
import { fetchCart, setCartQuantity } from '../api/client';
import type { Cart } from '../api/types';
import { formatCents } from '../format';

export function CartScreen({ cartId, refreshKey }: { cartId: string; refreshKey: number }) {
  const [cart, setCart] = useState<Cart | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchCart(cartId).then(setCart, (reason: Error) => setError(reason.message));
  }, [cartId, refreshKey]);

  async function changeQuantity(productId: number, quantity: number) {
    try {
      setCart(await setCartQuantity(cartId, productId, quantity));
      setError(null);
    } catch (reason) {
      setError((reason as Error).message);
    }
  }

  if (!cart) {
    return error ? <p role="alert">{error}</p> : <p>Loading…</p>;
  }
  if (cart.lines.length === 0) {
    return <p>Your cart is empty.</p>;
  }
  return (
    <section className="cart">
      {error && <p role="alert">{error}</p>}
      <ul>
        {cart.lines.map((line) => (
          <li key={line.productId}>
            <span>{line.name}</span>
            <span>{formatCents(line.unitPriceCents)}</span>
            <button type="button" onClick={() => changeQuantity(line.productId, line.quantity - 1)}>−</button>
            <span>{line.quantity}</span>
            <button type="button" onClick={() => changeQuantity(line.productId, line.quantity + 1)}>+</button>
            <span>{formatCents(line.lineTotalCents)}</span>
          </li>
        ))}
      </ul>
      <p className="total">Total: {formatCents(cart.totalCents)}</p>
    </section>
  );
}
""")
