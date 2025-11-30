# app.py
import streamlit as st
import pandas as pd
from datetime import date

from db import (
    init_db,
    validate_user,
    create_business,
    get_businesses,
    create_user,
    get_users_for_business,
    get_all_users,
    ensure_default_accounts,
    fetch_accounts,
    insert_transaction,
    update_transaction,
    delete_transaction,
    fetch_transactions,
    fetch_summary,
    count_businesses,
    count_users,
    count_transactions,
    create_customer,
    get_customers_for_business,
    create_vendor,
    get_vendors_for_business,
    create_invoice_with_items,
    get_invoices_for_business,
    record_payment,
)

# ---------- INITIAL SETUP ----------
init_db()
st.set_page_config(page_title="LedgerBook SaaS", layout="wide")

# ---------- AUTH / SESSION ----------

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.user = None


def show_login():
    st.title("📘 LedgerBook")
    st.subheader("🔐 Login")

    email = st.text_input("Email")
    password = st.text_input("Password", type="password")

    if st.button("Login"):
        user = validate_user(email, password)
        if user:
            st.session_state.logged_in = True
            st.session_state.user = {
                "id": user["id"],
                "email": user["email"],
                "role": user["role"],
                "business_id": user["business_id"],
            }
            st.success("Login successful! ✅")
            st.rerun()
        else:
            st.error("Invalid email or password.")


if not st.session_state.logged_in:
    show_login()
    st.stop()

user = st.session_state.user
role = user["role"]
business_id = user["business_id"]

st.sidebar.markdown(f"👤 **{user['email']}**")
st.sidebar.markdown(f"🔑 Role: **{role}**")
if business_id:
    st.sidebar.markdown(f"🏢 Business ID: **{business_id}**")

if st.sidebar.button("Logout"):
    st.session_state.logged_in = False
    st.session_state.user = None
    st.rerun()

st.title("📘 LedgerBook")

# =====================================================================
#                           HOST VIEWS
# =====================================================================

if role == "HOST":
    host_page = st.sidebar.radio(
        "Host Navigation",
        ["Host Dashboard", "Manage Businesses", "Manage Users"],
    )

    if host_page == "Host Dashboard":
        st.subheader("🌐 Host Dashboard - Platform Overview")
        total_biz = count_businesses()
        total_users = count_users()
        total_tx = count_transactions()
        c1, c2, c3 = st.columns(3)
        c1.metric("Businesses", total_biz)
        c2.metric("Users", total_users)
        c3.metric("Transactions", total_tx)

        st.markdown("---")
        st.subheader("📋 All Users")
        users_all = get_all_users()
        if users_all:
            df = pd.DataFrame(users_all)
            df.rename(
                columns={
                    "id": "User ID",
                    "email": "Email",
                    "role": "Role",
                    "business_id": "Business ID",
                    "business_name": "Business Name",
                },
                inplace=True,
            )
            st.dataframe(df)
        else:
            st.info("No users yet.")

    if host_page == "Manage Businesses":
        st.subheader("🏢 Manage Businesses")

        st.markdown("### Create New Business")
        with st.form("create_business_form"):
            name = st.text_input("Business Name")
            currency = st.selectbox("Currency", ["USD", "EUR", "INR"])
            fiscal_start = st.number_input(
                "Fiscal Year Start Month (1-12)", min_value=1, max_value=12, value=1
            )
            submitted = st.form_submit_button("Create Business")
        if submitted:
            if not name:
                st.error("Business name is required.")
            else:
                biz_id = create_business(name, currency, fiscal_start)
                st.success(f"Business created with ID: {biz_id}")

        st.markdown("---")
        st.markdown("### Existing Businesses")
        businesses = get_businesses()
        if businesses:
            df_b = pd.DataFrame(businesses)
            df_b.rename(
                columns={
                    "id": "ID",
                    "name": "Name",
                    "currency": "Currency",
                    "fiscal_year_start_month": "Fiscal Start Month",
                },
                inplace=True,
            )
            st.dataframe(df_b)
        else:
            st.info("No businesses yet.")

    if host_page == "Manage Users":
        st.subheader("👥 Manage Users (Host)")
        businesses = get_businesses()
        biz_map = {f"{b['id']} - {b['name']}": b["id"] for b in businesses}

        st.markdown("### Create User")
        with st.form("create_user_form_host"):
            email = st.text_input("User Email")
            raw_password = st.text_input("Password", type="password")
            new_role = st.selectbox("Role", ["HOST", "ADMIN", "USER"])
            biz_id_for_user = None
            if new_role in ("ADMIN", "USER"):
                if businesses:
                    biz_label = st.selectbox("Business", list(biz_map.keys()))
                    biz_id_for_user = biz_map[biz_label]
                else:
                    st.warning("No businesses available. Create one first.")
            submitted_user = st.form_submit_button("Create User")

        if submitted_user:
            if not email or not raw_password:
                st.error("Email and password required.")
            else:
                uid = create_user(email, raw_password, new_role, biz_id_for_user)
                st.success(f"User created with ID: {uid}")

        st.markdown("---")
        st.markdown("### All Users")
        users_all = get_all_users()
        if users_all:
            df_u = pd.DataFrame(users_all)
            df_u.rename(
                columns={
                    "id": "User ID",
                    "email": "Email",
                    "role": "Role",
                    "business_id": "Business ID",
                    "business_name": "Business Name",
                },
                inplace=True,
            )
            st.dataframe(df_u)
        else:
            st.info("No users yet.")

    st.stop()

# =====================================================================
#                   ADMIN / USER WORKSPACE NAV
# =====================================================================

if not business_id:
    st.error("No business linked to this user. Contact host/admin.")
    st.stop()

workspace_options = ["Home", "Insights", "Transactions", "Customers", "Vendors", "Sales"]
if role == "ADMIN":
    workspace_options.append("Manage Users")

workspace = st.sidebar.radio("Workspace", workspace_options)

# =====================================================================
#                               HOME
# =====================================================================

if workspace == "Home":
    st.subheader("🏠 Home")

    st.caption("Quick overview of workflows (Vendors, Customers, Company, Banking).")

    st.markdown("### 🧾 Vendors")
    v1, v2, v3, v4 = st.columns(4)
    with v1:
        st.write("Add / view vendors in the Vendors workspace.")
    with v2:
        st.write("Bills & inventory can be added later.")
    with v3:
        st.write("")
    with v4:
        st.write("")
    st.markdown("---")

    st.markdown("### 🧑‍💼 Customers & Sales")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.write("Add customers in the Customers workspace.")
    with c2:
        st.write("Create invoices in the Sales workspace.")
    with c3:
        st.write("Record payments from Sales → Invoices.")

    st.markdown("---")

    st.markdown("### 🏢 Company / 🏦 Banking")
    b1, b2, b3, b4, b5 = st.columns(5)
    with b1:
        st.write("Chart of Accounts via Transactions (accounts seeded by default).")
    with b2:
        st.write("Items & services can be layered on top later.")
    with b3:
        st.write("Calendar and reminders can be future enhancements.")
    with b4:
        st.write("Bank deposits, reconciliation not yet implemented.")
    with b5:
        st.write("")

# =====================================================================
#                             INSIGHTS
# =====================================================================

if workspace == "Insights":
    st.subheader("📈 Profit & Loss – Insights")

    ensure_default_accounts(business_id)
    total_income, total_expense, net_profit, expense_by_category = fetch_summary(
        business_id
    )

    col1, col2, col3 = st.columns(3)
    col1.metric("Total Income", f"${total_income:,.2f}")
    col2.metric("Total Expenses", f"${total_expense:,.2f}")
    col3.metric("Net Income", f"${net_profit:,.2f}")

    st.markdown("---")
    st.markdown("### 💸 Expenses by Category")

    if expense_by_category:
        df_exp = pd.DataFrame(expense_by_category)
        df_exp.columns = ["Category", "Total"]
        col_chart, col_table = st.columns(2)
        with col_chart:
            st.bar_chart(df_exp.set_index("Category"))
        with col_table:
            st.dataframe(df_exp.style.format({"Total": "${:,.2f}"}))
    else:
        st.info("No expenses recorded yet.")

    st.markdown("---")
    st.markdown("### 🧠 Text Insights")

    if total_income == 0 and total_expense == 0:
        st.write("Not enough data yet. Add some transactions to see insights.")
    else:
        lines = []
        lines.append(f"- Total income: **${total_income:,.2f}**")
        lines.append(f"- Total expenses: **${total_expense:,.2f}**")
        lines.append(
            f"- Net result: **${net_profit:,.2f}** "
            f"({'profit' if net_profit >= 0 else 'loss'})."
        )
        if expense_by_category:
            top_exp = max(expense_by_category, key=lambda r: r["total"])
            lines.append(
                f"- Top expense category: **{top_exp['category']}** "
                f"(${top_exp['total']:,.2f})."
            )
        if total_income > 0:
            savings_rate = (net_profit / total_income) * 100
            lines.append(
                f"- Approximate savings margin: **{savings_rate:.1f}%** of income."
            )
        st.markdown("\n".join(lines))

# =====================================================================
#                           TRANSACTIONS
# =====================================================================

if workspace == "Transactions":
    st.subheader("💳 Transactions – Income & Expenses")

    ensure_default_accounts(business_id)
    accounts = fetch_accounts(business_id)

    if not accounts:
        st.error("No accounts available.")
    else:
        income_accounts = [a for a in accounts if a["type"] == "INCOME"]
        expense_accounts = [a for a in accounts if a["type"] == "EXPENSE"]

        st.markdown("### ➕ Add Transaction")
        with st.form("add_transaction_form"):
            col1, col2 = st.columns(2)
            with col1:
                tx_date = st.date_input("Date", value=date.today())
            with col2:
                tx_type = st.selectbox("Type", ["INCOME", "EXPENSE"])

            description = st.text_input("Description", "")
            amount = st.number_input(
                "Amount",
                min_value=0.0,
                format="%.2f",
                step=1.0,
            )

            if tx_type == "INCOME":
                account_options = income_accounts
                account_label = "Income Account"
            else:
                account_options = expense_accounts
                account_label = "Expense Account"

            account_names = [
                f'{a["name"]} ({a["type"]})' for a in account_options
            ]
            selected_account = st.selectbox(account_label, options=account_names)

            submitted_add = st.form_submit_button("Save Transaction")

        if submitted_add:
            if amount <= 0:
                st.error("Amount must be greater than 0.")
            else:
                idx = account_names.index(selected_account)
                account_id = account_options[idx]["id"]
                insert_transaction(
                    business_id=business_id,
                    date=tx_date.isoformat(),
                    tx_type=tx_type,
                    description=description,
                    amount=amount,
                    account_id=account_id,
                )
                st.success("✅ Transaction saved.")
                st.rerun()

        st.markdown("---")
        st.markdown("### 📄 All Transactions")

        txs = fetch_transactions(business_id)
        if not txs:
            st.info("No transactions yet.")
        else:
            df = pd.DataFrame(txs)
            df.rename(
                columns={
                    "id": "ID",
                    "date": "Date",
                    "type": "Type",
                    "description": "Description",
                    "amount": "Amount",
                    "account_name": "Account",
                    "account_type": "Account Type",
                },
                inplace=True,
            )
            df["Amount"] = df["Amount"].astype(float)

            with st.expander("🔍 Filters"):
                colf1, colf2 = st.columns(2)
                with colf1:
                    type_filter = st.multiselect(
                        "Type",
                        options=["INCOME", "EXPENSE"],
                        default=["INCOME", "EXPENSE"],
                    )
                with colf2:
                    account_filter = st.multiselect(
                        "Account",
                        options=sorted(df["Account"].unique().tolist()),
                        default=sorted(df["Account"].unique().tolist()),
                    )

            filtered_df = df[
                df["Type"].isin(type_filter) & df["Account"].isin(account_filter)
            ]

            st.dataframe(
                filtered_df[
                    ["ID", "Date", "Type", "Description", "Account", "Account Type", "Amount"]
                ].style.format({"Amount": "${:,.2f}"})
            )

            csv_bytes = filtered_df.to_csv(index=False).encode("utf-8")
            st.download_button(
                "⬇️ Download as CSV",
                data=csv_bytes,
                file_name="ledgerbook_transactions.csv",
                mime="text/csv",
            )

            st.markdown("---")
            st.markdown("### ✏️ Edit / 🗑️ Delete Transaction")

            tx_ids = filtered_df["ID"].tolist()
            if not tx_ids:
                st.info("No transactions match current filters.")
            else:
                selected_id = st.selectbox("Select Transaction ID", options=tx_ids)
                selected_row = filtered_df[filtered_df["ID"] == selected_id].iloc[0]

                accounts_all = fetch_accounts(business_id)
                income_accounts_all = [a for a in accounts_all if a["type"] == "INCOME"]
                expense_accounts_all = [a for a in accounts_all if a["type"] == "EXPENSE"]

                with st.form("edit_delete_form"):
                    col1, col2 = st.columns(2)
                    with col1:
                        edit_date = st.date_input(
                            "Date",
                            value=date.fromisoformat(selected_row["Date"]),
                        )
                    with col2:
                        edit_type = st.selectbox(
                            "Type",
                            ["INCOME", "EXPENSE"],
                            index=0 if selected_row["Type"] == "INCOME" else 1,
                        )

                    edit_description = st.text_input(
                        "Description", value=selected_row["Description"] or ""
                    )
                    edit_amount = st.number_input(
                        "Amount",
                        min_value=0.0,
                        format="%.2f",
                        step=1.0,
                        value=float(selected_row["Amount"]),
                    )

                    if edit_type == "INCOME":
                        edit_options = income_accounts_all
                    else:
                        edit_options = expense_accounts_all

                    edit_account_names = [
                        f'{a["name"]} ({a["type"]})' for a in edit_options
                    ]
                    current_label = f"{selected_row['Account']} ({selected_row['Account Type']})"
                    default_index = (
                        edit_account_names.index(current_label)
                        if current_label in edit_account_names
                        else 0
                    )

                    edit_selected_account = st.selectbox(
                        "Account",
                        options=edit_account_names,
                        index=default_index,
                    )

                    colb1, colb2 = st.columns(2)
                    with colb1:
                        update_btn = st.form_submit_button("💾 Update")
                    with colb2:
                        delete_btn = st.form_submit_button("🗑️ Delete")

                if update_btn:
                    idx2 = edit_account_names.index(edit_selected_account)
                    account_id2 = edit_options[idx2]["id"]
                    update_transaction(
                        tx_id=int(selected_id),
                        business_id=business_id,
                        date=edit_date.isoformat(),
                        tx_type=edit_type,
                        description=edit_description,
                        amount=edit_amount,
                        account_id=account_id2,
                    )
                    st.success("Transaction updated ✅")
                    st.rerun()

                if delete_btn:
                    delete_transaction(int(selected_id), business_id)
                    st.success("Transaction deleted 🗑️")
                    st.rerun()

# =====================================================================
#                           CUSTOMERS
# =====================================================================

if workspace == "Customers":
    st.subheader("👥 Customers")

    st.markdown("### ➕ Add Customer")
    with st.form("add_customer_form"):
        cname = st.text_input("Name")
        cemail = st.text_input("Email", "")
        cphone = st.text_input("Phone", "")
        caddr = st.text_area("Address", "")
        submitted_cust = st.form_submit_button("Save Customer")

    if submitted_cust:
        if not cname:
            st.error("Name is required.")
        else:
            cid = create_customer(business_id, cname, cemail, cphone, caddr)
            st.success(f"Customer created with ID: {cid}")
            st.rerun()

    st.markdown("---")
    st.markdown("### 📋 Customer List")

    customers = get_customers_for_business(business_id)
    if customers:
        df_c = pd.DataFrame(customers)
        df_c.rename(
            columns={
                "id": "ID",
                "name": "Name",
                "email": "Email",
                "phone": "Phone",
                "address": "Address",
            },
            inplace=True,
        )
        st.dataframe(df_c)
    else:
        st.info("No customers yet.")

# =====================================================================
#                           VENDORS
# =====================================================================

if workspace == "Vendors":
    st.subheader("📦 Vendors")

    st.markdown("### ➕ Add Vendor")
    with st.form("add_vendor_form"):
        vname = st.text_input("Name")
        vemail = st.text_input("Email", "")
        vphone = st.text_input("Phone", "")
        vaddr = st.text_area("Address", "")
        submitted_vendor = st.form_submit_button("Save Vendor")

    if submitted_vendor:
        if not vname:
            st.error("Name is required.")
        else:
            vid = create_vendor(business_id, vname, vemail, vphone, vaddr)
            st.success(f"Vendor created with ID: {vid}")
            st.rerun()

    st.markdown("---")
    st.markdown("### 📋 Vendor List")

    vendors = get_vendors_for_business(business_id)
    if vendors:
        df_v = pd.DataFrame(vendors)
        df_v.rename(
            columns={
                "id": "ID",
                "name": "Name",
                "email": "Email",
                "phone": "Phone",
                "address": "Address",
            },
            inplace=True,
        )
        st.dataframe(df_v)
    else:
        st.info("No vendors yet.")

# =====================================================================
#                           SALES (INVOICES & PAYMENTS)
# =====================================================================

if workspace == "Sales":
    st.subheader("🧾 Sales – Invoices & Payments")

    ensure_default_accounts(business_id)
    accounts = fetch_accounts(business_id)
    income_accounts = [a for a in accounts if a["type"] == "INCOME"]

    customers = get_customers_for_business(business_id)

    st.markdown("### ➕ Create Invoice")

    if not customers:
        st.warning("You need at least one customer to create an invoice.")
    elif not income_accounts:
        st.warning("You need at least one INCOME account.")
    else:
        cust_names = [f"{c['name']} (ID {c['id']})" for c in customers]
        income_account_labels = [
            f"{a['name']} (ID {a['id']})" for a in income_accounts
        ]

        with st.form("create_invoice_form"):
            col1, col2 = st.columns(2)
            with col1:
                cust_label = st.selectbox("Customer", cust_names)
                invoice_number = st.text_input("Invoice Number")
            with col2:
                inv_date = st.date_input("Invoice Date", value=date.today())
                due_date = st.date_input("Due Date", value=date.today())

            notes = st.text_area("Notes", "")

            st.markdown("#### Line Items (up to 5)")
            items = []
            for i in range(1, 6):
                st.markdown(f"Item {i}")
                c1, c2, c3, c4 = st.columns([3, 1, 1, 2])
                with c1:
                    desc = st.text_input(f"Description {i}", key=f"desc_{i}")
                with c2:
                    qty = st.number_input(
                        f"Qty {i}",
                        min_value=0.0,
                        step=1.0,
                        key=f"qty_{i}",
                    )
                with c3:
                    price = st.number_input(
                        f"Unit Price {i}",
                        min_value=0.0,
                        step=1.0,
                        key=f"price_{i}",
                    )
                with c4:
                    acc_label = st.selectbox(
                        f"Income Account {i}",
                        options=income_account_labels,
                        key=f"acc_{i}",
                    )
                if desc and qty > 0 and price > 0:
                    acc_idx = income_account_labels.index(acc_label)
                    account_id = income_accounts[acc_idx]["id"]
                    items.append(
                        {
                            "description": desc,
                            "quantity": qty,
                            "unit_price": price,
                            "account_id": account_id,
                        }
                    )

            submitted_inv = st.form_submit_button("Save Invoice")

        if submitted_inv:
            if not invoice_number:
                st.error("Invoice number is required.")
            elif not items:
                st.error("Add at least one line item.")
            else:
                cust_idx = cust_names.index(cust_label)
                customer_id = customers[cust_idx]["id"]
                inv_id, total = create_invoice_with_items(
                    business_id=business_id,
                    customer_id=customer_id,
                    invoice_number=invoice_number,
                    invoice_date=inv_date.isoformat(),
                    due_date=due_date.isoformat(),
                    notes=notes,
                    items=items,
                    tax_rate=0.0,
                )
                st.success(
                    f"Invoice {invoice_number} created with ID {inv_id}, "
                    f"total ${total:,.2f}"
                )
                st.rerun()

    st.markdown("---")
    st.markdown("### 📋 Invoices List")

    invs = get_invoices_for_business(business_id)
    if invs:
        df_i = pd.DataFrame(invs)
        df_i.rename(
            columns={
                "id": "ID",
                "invoice_number": "Number",
                "invoice_date": "Invoice Date",
                "due_date": "Due Date",
                "status": "Status",
                "subtotal": "Subtotal",
                "tax": "Tax",
                "total": "Total",
                "customer_name": "Customer",
            },
            inplace=True,
        )
        df_i["Subtotal"] = df_i["Subtotal"].astype(float)
        df_i["Tax"] = df_i["Tax"].astype(float)
        df_i["Total"] = df_i["Total"].astype(float)

        st.dataframe(
            df_i[
                [
                    "ID",
                    "Number",
                    "Invoice Date",
                    "Due Date",
                    "Customer",
                    "Status",
                    "Subtotal",
                    "Tax",
                    "Total",
                ]
            ].style.format(
                {"Subtotal": "${:,.2f}", "Tax": "${:,.2f}", "Total": "${:,.2f}"}
            )
        )

        st.markdown("### 💳 Record Payment")
        inv_ids = df_i["ID"].tolist()
        sel_inv_id = st.selectbox("Select Invoice ID", options=inv_ids)
        sel_row = df_i[df_i["ID"] == sel_inv_id].iloc[0]

        with st.form("record_payment_form"):
            pay_date = st.date_input("Payment Date", value=date.today())
            amount = st.number_input(
                "Amount",
                min_value=0.0,
                value=float(sel_row["Total"]),
                format="%.2f",
            )
            method = st.text_input("Method (e.g. Cash, Card, Bank)", "Cash")
            ref = st.text_input("Reference (optional)", "")
            submitted_pay = st.form_submit_button("Save Payment")

        if submitted_pay:
            if amount <= 0:
                st.error("Amount must be greater than 0.")
            else:
                record_payment(
                    business_id=business_id,
                    invoice_id=int(sel_inv_id),
                    payment_date=pay_date.isoformat(),
                    amount=amount,
                    method=method,
                    reference=ref,
                )
                st.success("Payment recorded ✅")
                st.rerun()
    else:
        st.info("No invoices yet.")

# =====================================================================
#                       MANAGE USERS (ADMIN ONLY)
# =====================================================================

if role == "ADMIN" and workspace == "Manage Users":
    st.subheader("👥 Manage Users for Your Business")

    st.markdown("### Create User")
    with st.form("create_user_form_admin"):
        email = st.text_input("User Email")
        raw_password = st.text_input("Password", type="password")
        new_role = st.selectbox("Role", ["USER"])
        submitted_user = st.form_submit_button("Create User")

    if submitted_user:
        if not email or not raw_password:
            st.error("Email and password required.")
        else:
            uid = create_user(email, raw_password, new_role, business_id)
            st.success(f"User created with ID: {uid}")

    st.markdown("---")
    st.markdown("### Existing Users")

    users_biz = get_users_for_business(business_id)
    if users_biz:
        df_ub = pd.DataFrame(users_biz)
        df_ub.rename(
            columns={
                "id": "User ID",
                "email": "Email",
                "role": "Role",
                "business_id": "Business ID",
            },
            inplace=True,
        )
        st.dataframe(df_ub)
    else:
        st.info("No users yet.")
