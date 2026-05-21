"""
python_engine/database/seed.py
Crea y pobla bazarnicole.db con el esquema real del DatabaseService Flutter.
Úsalo en CI/CD cuando no existe la BD real, o localmente para pruebas.
"""

import logging
import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger(__name__)

DB_PATH = Path(__file__).resolve().parents[2] / "data" / "bazarnicole.db"

STORES = ["Bazar", "Tienda"]

CATEGORIES_BY_STORE = {
    "Bazar": [
        "Peluches", "Carteras", "Juguetes", "Portarretratos",
        "Accesorios de cocina", "Lamparas dormitorio", "Fundas de regalo",
        "Pelotas", "Zapatillas", "Mochilas", "Loncheras",
        "Accesorios para fiestas", "Lazos", "Vinchas", "Joyeria",
        "Perfumes", "Esmaltes y labiales", "Audifonos", "Billeteras",
        "Velas aromaticas", "Cajas para obsequios", "Espejos",
    ],
    "Tienda": [
        "Cuadernos", "Hojas A4", "Papel crepe", "Fomix",
        "Agendas", "Pinturas", "Lapices de colores", "Resaltadores",
        "Acuarelas", "Goma", "Silicona", "Lapiz", "Esferos",
        "Borrador", "Cintas", "Reglas", "Tijera", "Pilas",
        "Calculadora", "Peinillas", "Cepillo de dientes",
        "Llaveros", "Fosforeras", "Desodorantes",
    ],
}

PAYMENT_METHODS = [
    ("Efectivo", 1), ("Transferencia", 0),
    ("Tarjeta debito", 0), ("Tarjeta credito", 0),
]

SUPPLIERS = ["Comercial Rodriguez", "Distribuidora Norte", "Proveedor Central",
             "Bazar Mayorista", "Papeleria Total"]


def create_schema(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.executescript("""
    PRAGMA journal_mode=WAL;
    PRAGMA foreign_keys=ON;

    CREATE TABLE IF NOT EXISTS stores (
        id   INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE
    );

    CREATE TABLE IF NOT EXISTS categories (
        id   INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE
    );

    CREATE TABLE IF NOT EXISTS products (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        uid         TEXT,
        name        TEXT NOT NULL,
        sku         TEXT NOT NULL UNIQUE,
        aux_code    TEXT,
        description TEXT,
        tags        TEXT,
        category_id INTEGER,
        store_id    INTEGER,
        price       REAL NOT NULL DEFAULT 0,
        cost_price  REAL NOT NULL DEFAULT 0,
        iva_rate    REAL NOT NULL DEFAULT 0,
        profit_iva  REAL NOT NULL DEFAULT 0,
        images      TEXT,
        created_at  TEXT NOT NULL,
        FOREIGN KEY (category_id) REFERENCES categories(id),
        FOREIGN KEY (store_id) REFERENCES stores(id)
    );

    CREATE TABLE IF NOT EXISTS inventory (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        product_id INTEGER NOT NULL,
        store_id   INTEGER NOT NULL,
        stock      INTEGER NOT NULL DEFAULT 0,
        UNIQUE(product_id, store_id),
        FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
        FOREIGN KEY (store_id)   REFERENCES stores(id)   ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS clients (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        name       TEXT NOT NULL,
        phone      TEXT,
        email      TEXT,
        notes      TEXT,
        created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS suppliers (
        id    INTEGER PRIMARY KEY AUTOINCREMENT,
        name  TEXT NOT NULL UNIQUE,
        phone TEXT
    );

    CREATE TABLE IF NOT EXISTS purchases (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        store_id    INTEGER NOT NULL,
        supplier_id INTEGER,
        total       REAL NOT NULL DEFAULT 0,
        date        TEXT NOT NULL,
        FOREIGN KEY (store_id)    REFERENCES stores(id),
        FOREIGN KEY (supplier_id) REFERENCES suppliers(id)
    );

    CREATE TABLE IF NOT EXISTS purchase_items (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        purchase_id INTEGER NOT NULL,
        product_id  INTEGER NOT NULL,
        quantity    INTEGER NOT NULL,
        cost        REAL NOT NULL,
        FOREIGN KEY (purchase_id) REFERENCES purchases(id) ON DELETE CASCADE,
        FOREIGN KEY (product_id)  REFERENCES products(id)
    );

    CREATE TABLE IF NOT EXISTS sales (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        store_id  INTEGER NOT NULL,
        client_id INTEGER,
        date      TEXT NOT NULL,
        total     REAL NOT NULL DEFAULT 0,
        FOREIGN KEY (store_id)  REFERENCES stores(id),
        FOREIGN KEY (client_id) REFERENCES clients(id)
    );

    CREATE TABLE IF NOT EXISTS sale_items (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        sale_id    INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        quantity   INTEGER NOT NULL,
        price      REAL NOT NULL,
        FOREIGN KEY (sale_id)    REFERENCES sales(id) ON DELETE CASCADE,
        FOREIGN KEY (product_id) REFERENCES products(id)
    );

    CREATE TABLE IF NOT EXISTS inventory_movements (
        id            INTEGER PRIMARY KEY AUTOINCREMENT,
        product_id    INTEGER NOT NULL,
        from_store_id INTEGER NOT NULL,
        to_store_id   INTEGER NOT NULL,
        quantity      INTEGER NOT NULL,
        date          TEXT NOT NULL,
        FOREIGN KEY (product_id)    REFERENCES products(id),
        FOREIGN KEY (from_store_id) REFERENCES stores(id),
        FOREIGN KEY (to_store_id)   REFERENCES stores(id)
    );

    CREATE TABLE IF NOT EXISTS payment_methods (
        id      INTEGER PRIMARY KEY AUTOINCREMENT,
        name    TEXT NOT NULL UNIQUE,
        is_cash INTEGER NOT NULL DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS cash_sessions (
        id             INTEGER PRIMARY KEY AUTOINCREMENT,
        store_id       INTEGER NOT NULL,
        opening_amount REAL NOT NULL DEFAULT 0,
        closing_amount REAL,
        opened_at      TEXT NOT NULL,
        closed_at      TEXT,
        status         TEXT NOT NULL DEFAULT 'open',
        FOREIGN KEY (store_id) REFERENCES stores(id)
    );

    CREATE TABLE IF NOT EXISTS cash_movements (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id  INTEGER NOT NULL,
        type        TEXT NOT NULL,
        amount      REAL NOT NULL,
        method      TEXT NOT NULL DEFAULT 'Efectivo',
        description TEXT,
        created_at  TEXT NOT NULL,
        FOREIGN KEY (session_id) REFERENCES cash_sessions(id)
    );

    CREATE TABLE IF NOT EXISTS sale_payments (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        sale_id   INTEGER NOT NULL,
        method_id INTEGER NOT NULL,
        amount    REAL NOT NULL,
        FOREIGN KEY (sale_id)   REFERENCES sales(id) ON DELETE CASCADE,
        FOREIGN KEY (method_id) REFERENCES payment_methods(id)
    );

    CREATE TABLE IF NOT EXISTS credit_sales (
        id      INTEGER PRIMARY KEY AUTOINCREMENT,
        sale_id INTEGER NOT NULL UNIQUE,
        total   REAL NOT NULL,
        paid    REAL NOT NULL DEFAULT 0,
        status  TEXT NOT NULL DEFAULT 'pending',
        FOREIGN KEY (sale_id) REFERENCES sales(id)
    );

    CREATE TABLE IF NOT EXISTS credit_payments (
        id             INTEGER PRIMARY KEY AUTOINCREMENT,
        credit_sale_id INTEGER NOT NULL,
        amount         REAL NOT NULL,
        method_id      INTEGER NOT NULL,
        date           TEXT NOT NULL,
        FOREIGN KEY (credit_sale_id) REFERENCES credit_sales(id),
        FOREIGN KEY (method_id)      REFERENCES payment_methods(id)
    );

    CREATE TABLE IF NOT EXISTS users (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        uid        TEXT NOT NULL UNIQUE,
        email      TEXT NOT NULL UNIQUE,
        password   TEXT NOT NULL,
        name       TEXT NOT NULL,
        lastname   TEXT NOT NULL,
        role       TEXT NOT NULL DEFAULT 'cajero',
        is_active  INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL
    );
    """)
    conn.commit()
    logger.info("Esquema creado correctamente")


def seed_data(conn: sqlite3.Connection) -> None:
    rng = random.Random(42)
    cur = conn.cursor()

    # Stores
    for s in STORES:
        cur.execute("INSERT OR IGNORE INTO stores(name) VALUES(?)", (s,))
    conn.commit()
    store_ids = {r["name"]: r["id"]
                 for r in cur.execute("SELECT id,name FROM stores").fetchall()}

    # Categories
    all_cats = set()
    for cats in CATEGORIES_BY_STORE.values():
        all_cats.update(cats)
    for c in sorted(all_cats):
        cur.execute("INSERT OR IGNORE INTO categories(name) VALUES(?)", (c,))
    conn.commit()
    cat_ids = {r["name"]: r["id"] for r in cur.execute(
        "SELECT id,name FROM categories").fetchall()}

    # Payment methods
    for name, is_cash in PAYMENT_METHODS:
        cur.execute(
            "INSERT OR IGNORE INTO payment_methods(name,is_cash) VALUES(?,?)", (name, is_cash))
    conn.commit()
    pm_ids = {r["name"]: r["id"] for r in cur.execute(
        "SELECT id,name FROM payment_methods").fetchall()}

    # Suppliers
    for s in SUPPLIERS:
        cur.execute("INSERT OR IGNORE INTO suppliers(name) VALUES(?)", (s,))
    conn.commit()
    sup_ids = [r["id"]
               for r in cur.execute("SELECT id FROM suppliers").fetchall()]

    # Products
    products = []
    sku_n = 1
    for store_name, cats in CATEGORIES_BY_STORE.items():
        sid = store_ids[store_name]
        for cat_name in cats:
            cid = cat_ids[cat_name]
            for i in range(rng.randint(3, 8)):
                cost = round(rng.uniform(0.50, 15.0), 2)
                price = round(cost * rng.uniform(1.3, 2.5), 2)
                products.append({
                    "uid": f"UID{sku_n:04d}",
                    "name": f"{cat_name} #{i+1}",
                    "sku": f"SKU{sku_n:05d}",
                    "category_id": cid,
                    "store_id": sid,
                    "price": price,
                    "cost_price": cost,
                    "iva_rate": 0.0,
                    "profit_iva": round(price - cost, 2),
                    "created_at": "2024-01-01T00:00:00.000",
                })
                sku_n += 1

    cur.executemany("""
        INSERT OR IGNORE INTO products
          (uid,name,sku,category_id,store_id,price,cost_price,iva_rate,profit_iva,created_at)
        VALUES
          (:uid,:name,:sku,:category_id,:store_id,:price,:cost_price,:iva_rate,:profit_iva,:created_at)
    """, products)
    conn.commit()

    prod_rows = cur.execute(
        "SELECT id,store_id,cost_price,price FROM products").fetchall()
    prod_by_store: dict[int, list] = {}
    for r in prod_rows:
        prod_by_store.setdefault(r["store_id"], []).append(r)

    # Inventory
    for r in prod_rows:
        stock = rng.randint(0, 80)
        cur.execute(
            "INSERT OR IGNORE INTO inventory(product_id,store_id,stock) VALUES(?,?,?)",
            (r["id"], r["store_id"], stock),
        )
    conn.commit()

    # Clients
    clientes = [f"Cliente {i}" for i in range(1, 31)]
    for c in clientes:
        cur.execute(
            "INSERT OR IGNORE INTO clients(name,created_at) VALUES(?,?)",
            (c, "2024-01-01T00:00:00"),
        )
    conn.commit()
    client_ids = [r["id"]
                  for r in cur.execute("SELECT id FROM clients").fetchall()]

    # Sales + sale_items + sale_payments + cash_sessions + cash_movements (365 días)
    base_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    pm_list = list(pm_ids.items())  # [(name, id)]

    for day_offset in range(365):
        day = base_date - timedelta(days=364 - day_offset)
        day_str = day.strftime("%Y-%m-%dT%H:%M:%S")

        for store_name, sid in store_ids.items():
            prods = prod_by_store.get(sid, [])
            if not prods:
                continue

            # Cash session
            opening = round(rng.uniform(20, 100), 2)
            cur.execute(
                "INSERT INTO cash_sessions(store_id,opening_amount,opened_at,closed_at,status) VALUES(?,?,?,?,?)",
                (sid, opening, day_str, day_str, "closed"),
            )
            session_id = cur.lastrowid

            # Sales for the day
            n_sales = rng.randint(3, 20)
            for _ in range(n_sales):
                client_id = rng.choice(
                    client_ids) if rng.random() < 0.3 else None
                cur.execute(
                    "INSERT INTO sales(store_id,client_id,date,total) VALUES(?,?,?,?)",
                    (sid, client_id, day_str, 0),
                )
                sale_id = cur.lastrowid

                n_items = rng.randint(1, 5)
                sale_total = 0.0
                for _ in range(n_items):
                    prod = rng.choice(prods)
                    qty = rng.randint(1, 4)
                    price = prod["price"]
                    sale_total += price * qty
                    cur.execute(
                        "INSERT INTO sale_items(sale_id,product_id,quantity,price) VALUES(?,?,?,?)",
                        (sale_id, prod["id"], qty, price),
                    )

                sale_total = round(sale_total, 2)
                cur.execute("UPDATE sales SET total=? WHERE id=?",
                            (sale_total, sale_id))

                # Payment method
                pm_name, pm_id = rng.choice(pm_list)
                cur.execute(
                    "INSERT INTO sale_payments(sale_id,method_id,amount) VALUES(?,?,?)",
                    (sale_id, pm_id, sale_total),
                )

                # Cash movement
                cur.execute(
                    "INSERT INTO cash_movements(session_id,type,amount,method,description,created_at) VALUES(?,?,?,?,?,?)",
                    (session_id, "income", sale_total,
                     pm_name, f"Venta #{sale_id}", day_str),
                )

                # 8% créditos
                if rng.random() < 0.08:
                    paid = round(sale_total * rng.uniform(0, 0.6), 2)
                    status = "paid" if paid >= sale_total else "pending"
                    cur.execute(
                        "INSERT OR IGNORE INTO credit_sales(sale_id,total,paid,status) VALUES(?,?,?,?)",
                        (sale_id, sale_total, paid, status),
                    )

    conn.commit()
    logger.info("Datos de prueba generados correctamente")


if __name__ == "__main__":
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    logger.info(f"Creando BD: {DB_PATH}")
    create_schema(conn)
    seed_data(conn)
    # Resumen
    cur = conn.cursor()
    for table in ["stores", "products", "sales", "sale_items", "cash_sessions", "credit_sales"]:
        count = cur.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        logger.info(f"  {table}: {count:,} registros")
    conn.close()
    logger.info(f"✅ bazarnicole.db lista en {DB_PATH}")
