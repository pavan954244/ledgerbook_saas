# db.py
import sqlite3
from pathlib import Path
from datetime import datetime
import hashlib

DB_PATH = Path("ledgerbook.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def hash_password(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def init_db():
    """
    Core multi-tenant schema:
    - businesses
    - users (roles: HOST, ADMIN, USER)
    - accounts (per business)
    - transactions (per business)
    Sales / AR:
    - customers
    - invoices
    - invoice_items
    - payments
    Purchases / AP:
    - vendors
    """
    conn = get_connection()
    cur = conn.cursor()

    # Businesses
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS businesses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            currency TEXT DEFAULT 'USD',
            fiscal_year_start_month INTEGER DEFAULT 1,
            created_at TEXT NOT NULL
        );
        """
    )

    # Users
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL,          -- 'HOST', 'ADMIN', 'USER'
            business_id INTEGER,         -- NULL for HOST, required for ADMIN/USER
            created_at TEXT NOT NULL,
            FOREIGN KEY (business_id) REFERENCES businesses(id)
        );
        """
    )

    # Accounts
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            business_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            type TEXT NOT NULL,  -- 'INCOME' or 'EXPENSE'
            FOREIGN KEY (business_id) REFERENCES businesses(id)
        );
        """
    )

    # Transactions
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            business_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            type TEXT NOT NULL,          -- 'INCOME' or 'EXPENSE'
            description TEXT,
            amount REAL NOT NULL,
            account_id INTEGER,
            created_at TEXT NOT NULL,
            FOREIGN KEY (business_id) REFERENCES businesses(id),
            FOREIGN KEY (account_id) REFERENCES accounts(id)
        );
        """
    )

    # Customers (per business)
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            business_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            email TEXT,
            phone TEXT,
            address TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (business_id) REFERENCES businesses(id)
        );
        """
    )

    # Vendors (per business)
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS vendors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            business_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            email TEXT,
            phone TEXT,
            address TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (business_id) REFERENCES businesses(id)
        );
        """
    )

    # Invoices
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            business_id INTEGER NOT NULL,
            customer_id INTEGER NOT NULL,
            invoice_number TEXT NOT NULL,
            invoice_date TEXT NOT NULL,
            due_date TEXT,
            status TEXT NOT NULL,          -- 'DRAFT','SENT','PAID','VOID'
            subtotal REAL NOT NULL,
            tax REAL NOT NULL,
            total REAL NOT NULL,
            notes TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (business_id) REFERENCES businesses(id),
            FOREIGN KEY (customer_id) REFERENCES customers(id)
        );
        """
    )

    # Invoice items
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS invoice_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_id INTEGER NOT NULL,
            description TEXT NOT NULL,
            quantity REAL NOT NULL,
            unit_price REAL NOT NULL,
            line_total REAL NOT NULL,
            account_id INTEGER,
            FOREIGN KEY (invoice_id) REFERENCES invoices(id),
            FOREIGN KEY (account_id) REFERENCES accounts(id)
        );
        """
    )

    # Payments
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            business_id INTEGER NOT NULL,
            invoice_id INTEGER NOT NULL,
            payment_date TEXT NOT NULL,
            amount REAL NOT NULL,
            method TEXT,
            reference TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (business_id) REFERENCES businesses(id),
            FOREIGN KEY (invoice_id) REFERENCES invoices(id)
        );
        """
    )

    conn.commit()

    # Seed demo business, host, admin, accounts
    cur.execute("SELECT COUNT(*) AS cnt FROM businesses;")
    biz_count = cur.fetchone()["cnt"]
    now = datetime.utcnow().isoformat()

    if biz_count == 0:
        cur.execute(
            """
            INSERT INTO businesses (name, currency, fiscal_year_start_month, created_at)
            VALUES (?, ?, ?, ?);
            """,
            ("Demo Business", "USD", 1, now),
        )
        demo_business_id = cur.lastrowid
    else:
        cur.execute("SELECT id FROM businesses ORDER BY id LIMIT 1;")
        demo_business_id = cur.fetchone()["id"]

    cur.execute("SELECT COUNT(*) AS cnt FROM users;")
    user_count = cur.fetchone()["cnt"]

    if user_count == 0:
        # host
        cur.execute(
            """
            INSERT INTO users (email, password_hash, role, business_id, created_at)
            VALUES (?, ?, ?, ?, ?);
            """,
            (
                "host@ledgerbook.com",
                hash_password("host123"),
                "HOST",
                None,
                now,
            ),
        )
        # demo admin
        cur.execute(
            """
            INSERT INTO users (email, password_hash, role, business_id, created_at)
            VALUES (?, ?, ?, ?, ?);
            """,
            (
                "admin@demo.com",
                hash_password("admin123"),
                "ADMIN",
                demo_business_id,
                now,
            ),
        )

    ensure_default_accounts(demo_business_id, cur=cur)

    conn.commit()
    conn.close()


def ensure_default_accounts(business_id: int, cur=None):
    close_conn = False
    if cur is None:
        conn = get_connection()
        cur = conn.cursor()
        close_conn = True

    cur.execute(
        "SELECT COUNT(*) AS cnt FROM accounts WHERE business_id = ?;",
        (business_id,),
    )
    cnt = cur.fetchone()["cnt"]
    if cnt == 0:
        default_accounts = [
            ("Sales", "INCOME"),
            ("Services", "INCOME"),
            ("Other Income", "INCOME"),
            ("Rent", "EXPENSE"),
            ("Utilities", "EXPENSE"),
            ("Software Subscriptions", "EXPENSE"),
            ("Travel", "EXPENSE"),
            ("Marketing", "EXPENSE"),
            ("Other Expense", "EXPENSE"),
        ]
        cur.executemany(
            """
            INSERT INTO accounts (business_id, name, type)
            VALUES (?, ?, ?);
            """,
            [(business_id, n, t) for (n, t) in default_accounts],
        )

    if close_conn:
        conn.commit()
        conn.close()


# ---------- USER / BUSINESS ----------

def validate_user(email: str, password: str):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, email, password_hash, role, business_id FROM users WHERE email = ?;",
        (email,),
    )
    user = cur.fetchone()
    conn.close()
    if not user:
        return None
    if hash_password(password) != user["password_hash"]:
        return None
    return user


def create_business(name: str, currency: str = "USD", fiscal_year_start_month: int = 1):
    conn = get_connection()
    cur = conn.cursor()
    now = datetime.utcnow().isoformat()
    cur.execute(
        """
        INSERT INTO businesses (name, currency, fiscal_year_start_month, created_at)
        VALUES (?, ?, ?, ?);
        """,
        (name, currency, fiscal_year_start_month, now),
    )
    biz_id = cur.lastrowid
    ensure_default_accounts(biz_id, cur=cur)
    conn.commit()
    conn.close()
    return biz_id


def get_businesses():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, name, currency, fiscal_year_start_month FROM businesses ORDER BY id;"
    )
    rows = cur.fetchall()
    conn.close()
    return rows


def create_user(email: str, raw_password: str, role: str, business_id: int | None):
    conn = get_connection()
    cur = conn.cursor()
    now = datetime.utcnow().isoformat()
    cur.execute(
        """
        INSERT INTO users (email, password_hash, role, business_id, created_at)
        VALUES (?, ?, ?, ?, ?);
        """,
        (
            email,
            hash_password(raw_password),
            role,
            business_id,
            now,
        ),
    )
    uid = cur.lastrowid
    conn.commit()
    conn.close()
    return uid


def get_users_for_business(business_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, email, role, business_id
        FROM users
        WHERE business_id = ?
        ORDER BY id;
        """,
        (business_id,),
    )
    rows = cur.fetchall()
    conn.close()
    return rows


def get_all_users():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT u.id, u.email, u.role, u.business_id, b.name AS business_name
        FROM users u
        LEFT JOIN businesses b ON u.business_id = b.id
        ORDER BY u.id;
        """
    )
    rows = cur.fetchall()
    conn.close()
    return rows


# ---------- LEDGER (transactions) ----------

def fetch_accounts(business_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, name, type
        FROM accounts
        WHERE business_id = ?
        ORDER BY type, name;
        """,
        (business_id,),
    )
    rows = cur.fetchall()
    conn.close()
    return rows


def insert_transaction(business_id: int, date: str, tx_type: str,
                       description: str, amount: float, account_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO transactions (business_id, date, type, description, amount, account_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?);
        """,
        (
            business_id,
            date,
            tx_type,
            description,
            float(amount),
            account_id,
            datetime.utcnow().isoformat(),
        ),
    )
    conn.commit()
    conn.close()


def update_transaction(tx_id: int, business_id: int, date: str, tx_type: str,
                       description: str, amount: float, account_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE transactions
        SET date = ?, type = ?, description = ?, amount = ?, account_id = ?
        WHERE id = ? AND business_id = ?;
        """,
        (date, tx_type, description, float(amount), account_id, tx_id, business_id),
    )
    conn.commit()
    conn.close()


def delete_transaction(tx_id: int, business_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "DELETE FROM transactions WHERE id = ? AND business_id = ?;",
        (tx_id, business_id),
    )
    conn.commit()
    conn.close()


def fetch_transactions(business_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT t.id,
               t.date,
               t.type,
               t.description,
               t.amount,
               a.name AS account_name,
               a.type AS account_type
        FROM transactions t
        LEFT JOIN accounts a ON t.account_id = a.id
        WHERE t.business_id = ?
        ORDER BY date(t.date) DESC, t.id DESC;
        """,
        (business_id,),
    )
    rows = cur.fetchall()
    conn.close()
    return rows


def fetch_summary(business_id: int):
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        SELECT COALESCE(SUM(amount), 0) AS total_income
        FROM transactions
        WHERE business_id = ? AND type = 'INCOME';
        """,
        (business_id,),
    )
    total_income = cur.fetchone()["total_income"]

    cur.execute(
        """
        SELECT COALESCE(SUM(amount), 0) AS total_expense
        FROM transactions
        WHERE business_id = ? AND type = 'EXPENSE';
        """,
        (business_id,),
    )
    total_expense = cur.fetchone()["total_expense"]

    cur.execute(
        """
        SELECT a.name AS category,
               COALESCE(SUM(t.amount), 0) AS total
        FROM transactions t
        LEFT JOIN accounts a ON t.account_id = a.id
        WHERE t.business_id = ? AND t.type = 'EXPENSE'
        GROUP BY a.name
        ORDER BY total DESC;
        """,
        (business_id,),
    )
    expense_by_category = cur.fetchall()

    conn.close()
    net_profit = total_income - total_expense
    return total_income, total_expense, net_profit, expense_by_category


# ---------- PLATFORM STATS ----------

def count_businesses():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) AS cnt FROM businesses;")
    cnt = cur.fetchone()["cnt"]
    conn.close()
    return cnt


def count_users():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) AS cnt FROM users;")
    cnt = cur.fetchone()["cnt"]
    conn.close()
    return cnt


def count_transactions():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) AS cnt FROM transactions;")
    cnt = cur.fetchone()["cnt"]
    conn.close()
    return cnt


# ---------- CUSTOMERS & VENDORS ----------

def create_customer(business_id: int, name: str, email: str = "",
                    phone: str = "", address: str = ""):
    conn = get_connection()
    cur = conn.cursor()
    now = datetime.utcnow().isoformat()
    cur.execute(
        """
        INSERT INTO customers (business_id, name, email, phone, address, created_at)
        VALUES (?, ?, ?, ?, ?, ?);
        """,
        (business_id, name, email, phone, address, now),
    )
    cid = cur.lastrowid
    conn.commit()
    conn.close()
    return cid


def get_customers_for_business(business_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, name, email, phone, address
        FROM customers
        WHERE business_id = ?
        ORDER BY name;
        """,
        (business_id,),
    )
    rows = cur.fetchall()
    conn.close()
    return rows


def create_vendor(business_id: int, name: str, email: str = "",
                  phone: str = "", address: str = ""):
    conn = get_connection()
    cur = conn.cursor()
    now = datetime.utcnow().isoformat()
    cur.execute(
        """
        INSERT INTO vendors (business_id, name, email, phone, address, created_at)
        VALUES (?, ?, ?, ?, ?, ?);
        """,
        (business_id, name, email, phone, address, now),
    )
    vid = cur.lastrowid
    conn.commit()
    conn.close()
    return vid


def get_vendors_for_business(business_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, name, email, phone, address
        FROM vendors
        WHERE business_id = ?
        ORDER BY name;
        """,
        (business_id,),
    )
    rows = cur.fetchall()
    conn.close()
    return rows


# ---------- INVOICES & PAYMENTS ----------

def create_invoice_with_items(
    business_id: int,
    customer_id: int,
    invoice_number: str,
    invoice_date: str,
    due_date: str | None,
    notes: str,
    items: list[dict],
    tax_rate: float = 0.0,
):
    if not items:
        raise ValueError("Invoice must have at least one item")

    subtotal = 0.0
    for it in items:
        subtotal += float(it["quantity"]) * float(it["unit_price"])
    tax = subtotal * tax_rate
    total = subtotal + tax

    conn = get_connection()
    cur = conn.cursor()
    now = datetime.utcnow().isoformat()

    cur.execute(
        """
        INSERT INTO invoices (
          business_id, customer_id, invoice_number, invoice_date, due_date,
          status, subtotal, tax, total, notes, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """,
        (
            business_id,
            customer_id,
            invoice_number,
            invoice_date,
            due_date,
            "SENT",
            subtotal,
            tax,
            total,
            notes,
            now,
        ),
    )
    inv_id = cur.lastrowid

    for it in items:
        qty = float(it["quantity"])
        price = float(it["unit_price"])
        line_total = qty * price
        cur.execute(
            """
            INSERT INTO invoice_items (
              invoice_id, description, quantity, unit_price, line_total, account_id
            )
            VALUES (?, ?, ?, ?, ?, ?);
            """,
            (
                inv_id,
                it["description"],
                qty,
                price,
                line_total,
                it["account_id"],
            ),
        )

    conn.commit()
    conn.close()
    return inv_id, total


def get_invoices_for_business(business_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT i.id,
               i.invoice_number,
               i.invoice_date,
               i.due_date,
               i.status,
               i.subtotal,
               i.tax,
               i.total,
               c.name AS customer_name
        FROM invoices i
        LEFT JOIN customers c ON i.customer_id = c.id
        WHERE i.business_id = ?
        ORDER BY date(i.invoice_date) DESC, i.id DESC;
        """,
        (business_id,),
    )
    rows = cur.fetchall()
    conn.close()
    return rows


def record_payment(
    business_id: int,
    invoice_id: int,
    payment_date: str,
    amount: float,
    method: str = "",
    reference: str = "",
):
    conn = get_connection()
    cur = conn.cursor()
    now = datetime.utcnow().isoformat()

    cur.execute(
        """
        INSERT INTO payments (
          business_id, invoice_id, payment_date, amount, method, reference, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?);
        """,
        (
            business_id,
            invoice_id,
            payment_date,
            float(amount),
            method,
            reference,
            now,
        ),
    )

    # mark invoice as PAID if payment >= total
    cur.execute("SELECT total FROM invoices WHERE id = ?;", (invoice_id,))
    total = cur.fetchone()["total"]
    cur.execute(
        "SELECT COALESCE(SUM(amount), 0) AS paid FROM payments WHERE invoice_id = ?;",
        (invoice_id,),
    )
    paid = cur.fetchone()["paid"]
    new_status = "PAID" if paid >= total else "SENT"
    cur.execute(
        "UPDATE invoices SET status = ? WHERE id = ?;",
        (new_status, invoice_id),
    )

    conn.commit()
    conn.close()
