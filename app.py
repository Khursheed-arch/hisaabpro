"""
====================================================================
PROJECT: HisaabPro - Smart Ledger, Digital Passbook & Invoice Engine
FILE: app.py (Streamlit Web Interface)
====================================================================
"""

import os
import sqlite3
from datetime import date
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="HisaabPro - Digital Khata", page_icon="💰", layout="centered"
)

DB_FILE = os.path.join(os.path.dirname(__file__), "hisaabpro.db")


# ------------------------------------------------------------------
# DATABASE INITIALIZATION
# ------------------------------------------------------------------
def init_db():
  conn = sqlite3.connect(DB_FILE)
  cursor = conn.cursor()
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS ledger (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            txn_date TEXT NOT NULL,
            party_name TEXT NOT NULL,
            txn_type TEXT NOT NULL,
            payment_mode TEXT NOT NULL,
            amount REAL NOT NULL,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
  conn.commit()
  conn.close()


init_db()

# ------------------------------------------------------------------
# HEADER & TOP SUMMARY METRICS
# ------------------------------------------------------------------
st.title("💰 HisaabPro")
st.caption("Smart Personal Ledger, Udhaar Khata & Invoice Generator")


def load_raw_data():
  conn = sqlite3.connect(DB_FILE)
  df = pd.read_sql_query(
      """
        SELECT id, txn_date, party_name, txn_type, payment_mode, amount, description 
        FROM ledger 
        ORDER BY txn_date ASC, id ASC
    """,
      conn,
  )
  conn.close()
  return df


df_raw = load_raw_data()

# Calculate Running Balance & Overall Cards
cash_balance = 0.0
total_income = 0.0
total_expense = 0.0
total_lena_hai = 0.0
total_dena_hai = 0.0

if not df_raw.empty:
  for _, row in df_raw.iterrows():
    t_type = row["txn_type"]
    amt = row["amount"]
    if t_type == "INCOME":
      total_income += amt
      cash_balance += amt
    elif t_type == "EXPENSE":
      total_expense += amt
      cash_balance -= amt
    elif t_type == "UDHAAR_DIYA":
      total_lena_hai += amt
      cash_balance -= amt
    elif t_type == "UDHAAR_LIYA":
      total_dena_hai += amt
      cash_balance += amt

# Metric Cards
m1, m2 = st.columns(2)
m1.metric("💵 Pocket/Bank Balance", f"₹{cash_balance:,.2f}")
m2.metric("🟢 Kul Aamdani (Income)", f"₹{total_income:,.2f}")

m3, m4, m5 = st.columns(3)
m3.metric("🔴 Kharcha (Expense)", f"₹{total_expense:,.2f}")
m4.metric("📈 Lena Hai (Market Udhaar)", f"₹{total_lena_hai:,.2f}")
m5.metric("📉 Dena Hai (Karz)", f"₹{total_dena_hai:,.2f}")

st.divider()

# ------------------------------------------------------------------
# MAIN APP TABS
# ------------------------------------------------------------------
tab_add, tab_passbook, tab_khata, tab_invoice = st.tabs([
    "➕ Naya Hisaab (Entry)",
    "📖 Bank Passbook",
    "👥 Udhaar Khata (Parties)",
    "🧾 Slip & Invoice",
])

# ------------------------------------------------------------------
# TAB 1: ADD TRANSACTION (BACKDATED SUPPORT)
# ------------------------------------------------------------------
with tab_add:
  st.subheader("Transaction Entry")

  with st.form("add_txn_form", clear_on_submit=True):
    col_d, col_m = st.columns(2)
    entry_date = col_d.date_input("Date (Taareekh)", value=date.today())
    pay_mode = col_m.selectbox("Payment Mode", ["UPI", "Cash", "Bank Transfer"])

    party = st.text_input(
        "Kiske saath hisaab hua? (Party / Dukan / Vyakti ka Naam)"
    )

    type_options = {
        "INCOME": "🟢 Income / Salary (Paisa Aaya)",
        "EXPENSE": "🔴 Expense (Kharcha Kiya)",
        "UDHAAR_DIYA": "📤 Udhaar Diya (Kisi ko diya - Lena hai)",
        "UDHAAR_LIYA": "📥 Udhaar Liya (Kisi se liya - Dena hai)",
    }
    selected_type_key = st.selectbox(
        "Hisaab ka Prakar (Type)",
        options=list(type_options.keys()),
        format_func=lambda x: type_options[x],
    )

    amount = st.number_input(
        "Rupaye (Amount ₹)", min_value=1.0, step=50.0, value=500.0
    )
    desc = st.text_area(
        "Details / Note (Kyu diya, kiske liye, bill number, etc.)"
    )

    submit = st.form_submit_button(
        "💾 Hisaab Save Karein", use_container_width=True
    )

    if submit:
      if not party.strip():
        st.error("Kripya Party ya Dukan ka naam zaroor likhein!")
      else:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute(
            """
                    INSERT INTO ledger (txn_date, party_name, txn_type, payment_mode, amount, description)
                    VALUES (?, ?, ?, ?, ?, ?)
                """,
            (
                str(entry_date),
                party.strip().title(),
                selected_type_key,
                pay_mode,
                amount,
                desc.strip(),
            ),
        )
        conn.commit()
        conn.close()
        st.success(
            f"✅ ₹{amount:,.2f} ka hisaab '{party.title()}' ke naam save ho"
            " gaya!"
        )
        st.rerun()

# ------------------------------------------------------------------
# TAB 2: BANK PASSBOOK RUNNING STATEMENT
# ------------------------------------------------------------------
with tab_passbook:
  st.subheader("📖 Passbook Running Statement")

  if df_raw.empty:
    st.info("Abhi koi hisaab darj nahi hai.")
  else:
    # Build Running Balance Table
    passbook_rows = []
    bal = 0.0
    for _, r in df_raw.iterrows():
      credit = (
          r["amount"] if r["txn_type"] in ("INCOME", "UDHAAR_LIYA") else 0.0
      )
      debit = (
          r["amount"] if r["txn_type"] in ("EXPENSE", "UDHAAR_DIYA") else 0.0
      )

      bal += credit - debit

      passbook_rows.append({
          "Date": r["txn_date"],
          "Party / Details": r["party_name"],
          "Type": r["txn_type"],
          "Mode": r["payment_mode"],
          "Credit (₹)": credit if credit > 0 else None,
          "Debit (₹)": debit if debit > 0 else None,
          "Balance (₹)": bal,
          "Note": r["description"],
      })

    df_pb = pd.DataFrame(passbook_rows)

    # Format Display Table
    st.dataframe(
        df_pb.style.format({
            "Credit (₹)": lambda x: f"₹{x:,.2f}" if pd.notnull(x) else "-",
            "Debit (₹)": lambda x: f"₹{x:,.2f}" if pd.notnull(x) else "-",
            "Balance (₹)": "₹{:,.2f}",
        }),
        use_container_width=True,
    )

    # Download Option
    csv_data = df_pb.to_csv(index=False).encode("utf-8")
    st.download_button(
        "📥 Download Full Passbook (CSV/Excel)",
        data=csv_data,
        file_name="hisaabpro_passbook.csv",
        mime="text/csv",
    )

# ------------------------------------------------------------------
# TAB 3: UDHAAR KHATA (PARTY-WISE BALANCES)
# ------------------------------------------------------------------
with tab_khata:
  st.subheader("👥 Party-Wise Udhaar & Khata Summary")

  if df_raw.empty:
    st.info("Koi records nahi hain.")
  else:
    parties = df_raw["party_name"].unique()
    party_summary_list = []

    for p in parties:
      sub_df = df_raw[df_raw["party_name"] == p]
      given = sub_df[sub_df["txn_type"].isin(["UDHAAR_DIYA", "EXPENSE"])][
          "amount"
      ].sum()
      received = sub_df[sub_df["txn_type"].isin(["UDHAAR_LIYA", "INCOME"])][
          "amount"
      ].sum()
      net = given - received

      status = "Hisaab Barabar"
      if net > 0:
        status = f"🟢 Lena Hai: ₹{net:,.2f}"
      elif net < 0:
        status = f"🔴 Dena Hai: ₹{abs(net):,.2f}"

      party_summary_list.append({
          "Party Name": p,
          "Total Diya (₹)": given,
          "Total Aaya (₹)": received,
          "Status / Baki": status,
      })

    st.dataframe(
        pd.DataFrame(party_summary_list).style.format({
            "Total Diya (₹)": "₹{:,.2f}",
            "Total Aaya (₹)": "₹{:,.2f}",
        }),
        use_container_width=True,
    )

# ------------------------------------------------------------------
# TAB 4: DIGITAL SLIP / INVOICE GENERATOR
# ------------------------------------------------------------------
with tab_invoice:
  st.subheader("🧾 Generate & Share Slip")

  if df_raw.empty:
    st.info("Slip generate karne ke liye pehle hisaab add karein.")
  else:
    txn_options = {
        row["id"]: (
            f"#{row['id']} | {row['txn_date']} | {row['party_name']} |"
            f" ₹{row['amount']:,.2f} ({row['txn_type']})"
        )
        for _, row in df_raw.iterrows()
    }

    selected_id = st.selectbox(
        "Kiski Slip / Invoice chahiye?",
        options=list(txn_options.keys()),
        format_func=lambda x: txn_options[x],
    )

    t_data = df_raw[df_raw["id"] == selected_id].iloc[0]

    type_title = {
        "INCOME": "PAYMENT RECEIPT",
        "EXPENSE": "EXPENSE VOUCHER",
        "UDHAAR_DIYA": "LOAN SLIP (LENA HAI)",
        "UDHAAR_LIYA": "BORROWING SLIP (DENA HAI)",
    }.get(t_data["txn_type"], "TRANSACTION SLIP")

    slip_text = f"""========================================
           {type_title}
========================================
Slip No      : SLIP-{t_data['id']:04d}
Date         : {t_data['txn_date']}
Party Name   : {t_data['party_name']}
Payment Mode : {t_data['payment_mode']}
----------------------------------------
Description  : {t_data['description'] if t_data['description'] else 'N/A'}
----------------------------------------
TOTAL AMOUNT : ₹{t_data['amount']:,.2f}
========================================
Status       : Confirmed & Digitally Logged
HisaabPro Digital Khata
========================================"""

    st.code(slip_text, language="text")
    st.caption(
        "💡 Upar diye gaye slip ko copy karke WhatsApp par kisi ko bhi bhej"
        " sakte hain ya browser print (Ctrl+P) kar sakte hain."
    )
