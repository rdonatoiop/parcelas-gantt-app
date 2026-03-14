import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import re
import io
from datetime import datetime
from dateutil.relativedelta import relativedelta

st.set_page_config(layout="wide")
st.title("Parcelas – Gantt de Pagamentos")

# ----------------------------
# UI controls
# ----------------------------
uploaded_file = st.file_uploader("Upload CSV da fatura", type="csv")
start_month = st.date_input(
    "Mês inicial da projeção",
    value=datetime.today().replace(day=1)
)

# ----------------------------
# Helper functions
# ----------------------------
def parse_brl(value):
    value = value.replace("R$", "").replace(".", "").replace(",", ".").strip()
    return float(value)

def parse_parcela(p):
    m = re.match(r"(\d+)\s*de\s*(\d+)", p)
    if not m:
        return None, None
    return int(m.group(1)), int(m.group(2))

def format_brl(v):
    return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

# ----------------------------
# Main logic
# ----------------------------
if uploaded_file:
    df = pd.read_csv(uploaded_file, sep=";")
    df = df[["Valor", "Parcela"]]
    df = df[df["Parcela"].notna()]
    df = df[df["Parcela"].str.strip() != "-"]

    df["Valor"] = df["Valor"].apply(parse_brl)

    df[["parcela_atual", "parcela_total"]] = df["Parcela"].apply(
        lambda x: pd.Series(parse_parcela(x))
    )

    # Fix 1: drop rows where parsing failed (e.g. " de 1" with no leading digit)
    df = df[df["parcela_atual"].notna()]

    df["remaining"] = df["parcela_total"] - df["parcela_atual"] + 1

    agg = (
        df.groupby("Parcela", as_index=False)
          .agg(
              total_value=("Valor", "sum"),
              remaining=("remaining", "first")
          )
    )

    # Order by remaining ASC
    agg = agg.sort_values("remaining", ascending=True).reset_index(drop=True)

    # Fix 2: cast to int so range() doesn't choke on numpy.float64
    max_months = int(agg["remaining"].max())

    start_month = datetime(start_month.year, start_month.month, 1)
    months = [
        start_month + relativedelta(months=i)
        for i in range(max_months)
    ]

    # Monthly totals
    monthly_totals = [
        agg.loc[agg["remaining"] > i, "total_value"].sum()
        for i in range(max_months)
    ]

    month_labels = [
        f"{m.strftime('%b/%y')}  R$ {format_brl(t)}"
        for m, t in zip(months, monthly_totals)
    ]

    # ----------------------------
    # Plot
    # ----------------------------
    fig, ax = plt.subplots(figsize=(14, 0.6 * len(agg)))

    for y, row in agg.iterrows():
        ax.barh(y=y, width=row["remaining"], left=0, height=0.6)

    y_labels = [
        f"R$ {format_brl(row.total_value)} ({row.Parcela})"
        for _, row in agg.iterrows()
    ]

    ax.set_yticks(range(len(y_labels)))
    ax.set_yticklabels(y_labels)
    ax.set_xticks(range(len(month_labels)))
    ax.set_xticklabels(month_labels, rotation=45, ha="right")
    ax.set_xlabel("Mês")
    ax.set_title("Parcelas Agregadas")
    ax.invert_yaxis()
    ax.grid(axis="x", linestyle="--", alpha=0.4)

    st.pyplot(fig)

    # ----------------------------
    # Download PNG
    # ----------------------------
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
    st.download_button(
        "Download PNG",
        data=buf.getvalue(),
        file_name="parcelas_gantt.png",
        mime="image/png"
    )