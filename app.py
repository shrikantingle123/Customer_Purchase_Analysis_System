import csv
import io
import os
from flask import Response
from collections import defaultdict
from datetime import datetime
from io import StringIO
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from flask import (
    Flask, render_template, request, redirect, url_for,
    flash, send_file,session
)

# ---------------------------------------------------------
# APPLICATION SETTINGS
# ---------------------------------------------------------

app = Flask(__name__)
app.secret_key = "change-this-to-a-long-random-secret-key"
app.secret_key = "customer-purchase-analysis-secret-key"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
STATIC_DIR = os.path.join(BASE_DIR, "static")

CUSTOMERS_FILE = os.path.join(DATA_DIR, "customers.csv")
PURCHASES_FILE = os.path.join(DATA_DIR, "purchases.csv")

CUSTOMER_FIELDS = ["customer_id", "name", "city"]
PURCHASE_FIELDS = ["purchase_id", "customer_id", "date", "amount"]


# ---------------------------------------------------------
# FILE AND CSV HELPERS
# ---------------------------------------------------------

def prepare_files():
    """Create project folders and CSV files if they do not exist."""
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(STATIC_DIR, exist_ok=True)

    if not os.path.exists(CUSTOMERS_FILE):
        with open(CUSTOMERS_FILE, "w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=CUSTOMER_FIELDS)
            writer.writeheader()

    if not os.path.exists(PURCHASES_FILE):
        with open(PURCHASES_FILE, "w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=PURCHASE_FIELDS)
            writer.writeheader()


def read_csv(file_path):
    """Read a CSV file and return a list of dictionaries."""
    prepare_files()

    if not os.path.exists(file_path):
        return []

    with open(file_path, "r", newline="", encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def write_csv(file_path, rows, fields):
    """Write a list of dictionaries to a CSV file."""
    prepare_files()

    with open(file_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def next_id(rows, field_name, prefix):
    """Create the next ID, for example PUR001."""
    highest = 0
    for row in rows:
        value = str(row.get(field_name, ""))
        digits = "".join(character for character in value if character.isdigit())
        if digits:
            highest = max(highest, int(digits))
    return f"{prefix}{highest + 1:03d}"


def parse_amount(value):
    """Convert an amount to a positive float."""
    amount = float(value)
    if amount <= 0:
        raise ValueError("Amount must be greater than zero.")
    return amount


# ---------------------------------------------------------
# ANALYSIS
# ---------------------------------------------------------

def get_analysis():
    """Calculate customer-wise purchase analysis for the dashboard."""
    customers = read_csv(CUSTOMERS_FILE)
    purchases = read_csv(PURCHASES_FILE)

    spending = defaultdict(float)
    order_count = defaultdict(int)
    customer_lookup = {
        customer["customer_id"]: customer for customer in customers
    }

    valid_purchases = []

    for purchase in purchases:
        customer_id = purchase.get("customer_id", "").strip()

        # Ignore purchase rows that do not belong to a known customer.
        if customer_id not in customer_lookup:
            continue

        try:
            amount = float(purchase.get("amount", 0) or 0)
        except (TypeError, ValueError):
            amount = 0.0

        purchase["amount"] = amount
        purchase["customer_name"] = customer_lookup[customer_id].get("name", "")
        spending[customer_id] += amount
        order_count[customer_id] += 1
        valid_purchases.append(purchase)

    customer_summary = []

    for customer in customers:
        customer_id = customer.get("customer_id", "")
        count = order_count[customer_id]
        total = spending[customer_id]

        if total >= 10000:
            tier = "High"
        elif total >= 5000:
            tier = "Medium"
        else:
            tier = "Low"

        customer_summary.append({
            "customer_id": customer_id,
            "name": customer.get("name", ""),
            "city": customer.get("city", ""),
            "orders": count,
            "spending": round(total, 2),
            "total_spending": round(total, 2),
            "average_order_value": round(total / count, 2) if count else 0,
            "type": "Repeat" if count > 1 else "One-time",
            "tier": tier
        })

    top_customers = sorted(
    customer_summary,
    key=lambda item: item["spending"],
    reverse=True
)[:5]

    total_revenue = round(sum(spending.values()), 2)
    total_orders = len(valid_purchases)
    repeat_customers = sum(
        1 for customer in customer_summary if customer["orders"] > 1
    )
    repeat_rate = (
        round((repeat_customers / len(customers)) * 100, 2)
        if customers else 0
    )

    average_order_value = (
        round(total_revenue / total_orders, 2) if total_orders else 0
    )

    return {
        "customers": customer_summary,
        "total_customers": len(customers),
        "total_orders": total_orders,
        "total_revenue": total_revenue,
        "average_order_value": average_order_value,
        "repeat_customers": repeat_customers,
        "repeat_purchase_rate": repeat_rate,
        "top_customers": top_customers,
        "purchases": valid_purchases
    }


# ---------------------------------------------------------
# CHART FUNCTIONS
# ---------------------------------------------------------

def create_customer_chart(data):
    """Create a professional top customers spending chart."""

    customers = (data.get("top_customers") or [])[:5]

    plt.figure(figsize=(10, 5))
    ax = plt.gca()

    if customers:
        names = [
            str(c.get("name") or c.get("customer_id") or "Customer")
            for c in customers
        ]

        values = [
            float(c.get("spending") or 0)
            for c in customers
        ]

        bars = plt.bar(names,values,
        color="#3498DB",
        edgecolor="white",
        width=0.6
)

        # Display spending values
        for bar, value in zip(bars, values):
            ax.text(
                bar.get_width(),
                bar.get_y() + bar.get_height() / 2,
                f" ₹{value:,.0f}",
                va="center",
                fontsize=10,
                fontweight="bold"
            )

        ax.set_xlabel("Total Spending (₹)", fontsize=11)
        ax.set_ylabel("Customers", fontsize=11)

        ax.grid(axis="x", linestyle="--", alpha=0.25)
        ax.set_axisbelow(True)

    else:
        ax.text(
            0.5, 0.5,
            "No customer purchase data available",
            ha="center",
            va="center",
            fontsize=12
        )

    ax.set_title(
        "Top 5 Customers by Spending",
        fontsize=16,
        fontweight="bold",
        pad=18
    )

    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout()

    filename = "customer_spending.png"

    plt.savefig(
        os.path.join(STATIC_DIR, filename),
        dpi=160,
        bbox_inches="tight",
        facecolor="white"
    )

    plt.close()

    return filename

def style_chart(ax, title, xlabel="", ylabel=""):
    ax.set_title(
        title,
        fontsize=15,
        fontweight="bold",
        pad=18
    )

    ax.set_xlabel(xlabel, fontsize=10)
    ax.set_ylabel(ylabel, fontsize=10)

    ax.set_facecolor("#ffffff")
    ax.grid(axis="y", linestyle="--", alpha=0.25)

    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    ax.tick_params(axis="both", labelsize=9)


def create_customer_type_chart(data):

    data = data or {}
    customers = data.get("customers") or []

    one_time = sum(
        1 for c in customers
        if c.get("type") == "One-time"
    )

    repeat = sum(
        1 for c in customers
        if c.get("type") == "Repeat"
    )

    labels = ["One-time Customers", "Repeat Customers"]
    values = [one_time, repeat]

    plt.figure(figsize=(7, 5))

    if sum(values) > 0:
        plt.pie(
            values,
            labels=labels,
            autopct="%1.1f%%",
            startangle=90,
            explode=(0.05, 0.05),
            shadow=True,
            wedgeprops={
                "edgecolor": "white",
                "linewidth": 2
            },
            textprops={"fontsize": 11}
        )
    else:
        plt.text(
            0.5, 0.5,
            "No customer data available",
            ha="center",
            va="center"
        )

    plt.title(
        "Customer Purchase Type",
        fontsize=15,
        fontweight="bold"
    )

    plt.tight_layout()

    filename = "customer_types.png"

    plt.savefig(
        os.path.join(STATIC_DIR, filename),
        dpi=160,
        bbox_inches="tight"
    )

    plt.close()

    return filename


def create_monthly_chart(data):
    """Create a monthly sales line chart."""
    data = data or {}
    purchases = data.get("purchases") or []
    monthly_totals = defaultdict(float)

    accepted_formats = ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y")

    for purchase in purchases:
        date_text = str(purchase.get("date", "")).strip()
        parsed_date = None

        for date_format in accepted_formats:
            try:
                parsed_date = datetime.strptime(date_text, date_format)
                break
            except ValueError:
                continue

        if parsed_date:
            month = parsed_date.strftime("%b %Y")
            monthly_totals[month] += float(purchase.get("amount", 0) or 0)

    months = sorted(
        monthly_totals,
        key=lambda month: datetime.strptime(month, "%b %Y")
    )
    values = [monthly_totals[month] for month in months]

    plt.figure(figsize=(8, 4))

    if months:
        plt.plot(months, values, marker="o", linewidth=2)
        plt.grid(True, linestyle="--", alpha=0.4)
        plt.xticks(rotation=30, ha="right")
    else:
        plt.text(0.5, 0.5, "No valid dated purchases",
                 ha="center", va="center")

    plt.title("Monthly Sales Trend")
    plt.xlabel("Month")
    plt.ylabel("Sales (Rs.)")
    plt.tight_layout()

    filename = "monthly_trends.png"
    plt.savefig(os.path.join(STATIC_DIR, filename))
    plt.close()

    return filename


def create_city_chart(data):
    """Create a line chart of total purchase spending by city."""
    data = data or {}
    city_totals = defaultdict(float)

    for customer in data.get("customers") or []:
        city = customer.get("city") or "Unknown"
        city_totals[city] += float(customer.get("spending", 0) or 0)

    cities = sorted(city_totals.keys())
    values = [city_totals[city] for city in cities]

    plt.figure(figsize=(8, 4))

    if cities:
        plt.plot(cities, values, marker="o", linewidth=2)
        plt.xticks(rotation=25, ha="right")
        plt.grid(True, linestyle="--", alpha=0.4)
    else:
        plt.text(0.5, 0.5, "No city data",
                 ha="center", va="center")
        plt.xticks([])
        plt.yticks([])

    plt.title("City-wise Sales Trend")
    plt.xlabel("City")
    plt.ylabel("Total Spending (Rs.)")
    plt.tight_layout()

    filename = "city_sales.png"
    plt.savefig(os.path.join(STATIC_DIR, filename))
    plt.close()
    return filename

#_________________________________
# Login Page Routes 
#______________________________

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        if username == "login" and password == "login123":
            session["logged_in"] = True
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid username or password", "error")

    return render_template("login.html")

# ---------------------------------------------------------
# DASHBOARD AND CUSTOMER ROUTES
# ---------------------------------------------------------


@app.route("/")
def home():
    return redirect(url_for("login"))

@app.route("/dashboard")
def dashboard():
    if not session.get("logged_in"):
        return redirect(url_for("login"))

    data = get_analysis()

    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()

    purchases = data.get("purchases", [])

    # Convert selected dates
    try:
        start = datetime.strptime(start_date, "%Y-%m-%d").date() if start_date else None
        end = datetime.strptime(end_date, "%Y-%m-%d").date() if end_date else None
    except ValueError:
        flash("Invalid date selected.", "error")
        return redirect(url_for("dashboard"))

    if start and end and start > end:
        flash("Start date cannot be after end date.", "error")
        return redirect(url_for("dashboard"))

    # Filter purchases
    filtered_purchases = []

    for purchase in purchases:
        purchase_date = None

        for date_format in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
            try:
                purchase_date = datetime.strptime(
                    purchase.get("date", ""), date_format
                ).date()
                break
            except ValueError:
                continue

        if purchase_date is None:
            continue

        if start and purchase_date < start:
            continue

        if end and purchase_date > end:
            continue

        filtered_purchases.append(purchase)
        data["purchases"] = filtered_purchases

    # Recalculate customer statistics
    customers = data.get("customers", [])
    spending = defaultdict(float)
    order_count = defaultdict(int)

    for purchase in filtered_purchases:
        customer_id = purchase.get("customer_id", "")
        spending[customer_id] += float(purchase.get("amount", 0))
        order_count[customer_id] += 1

    customer_summary = []

    for customer in customers:
        customer_id = customer.get("customer_id", "")
        total = spending[customer_id]
        count = order_count[customer_id]

        customer_summary.append({
            **customer,
            "spending": round(total, 2),
            "orders": count,
            "average_order_value": round(total / count, 2) if count else 0,
            "type": "Repeat" if count > 1 else "One-time"
        })

    total_revenue = sum(spending.values())
    total_orders = len(filtered_purchases)
    repeat_customers = sum(
        1 for customer in customer_summary
        if customer["orders"] > 1
    )

    data.update({
        "purchases": filtered_purchases,
        "customers": customer_summary,
        "top_customers": sorted(
            customer_summary,
            key=lambda x: x["spending"],
            reverse=True
        ),
        "total_orders": total_orders,
        "total_revenue": round(total_revenue, 2),
        "average_order_value": round(
            total_revenue / total_orders, 2
        ) if total_orders else 0,
        "repeat_customers": repeat_customers
    })
    

    # Create charts
    chart_filename = create_customer_chart(data)
    type_chart_filename = create_customer_type_chart(data)
    monthly_chart_filename = create_monthly_chart(data)
    city_chart_filename = create_city_chart(data)

    return render_template(
        "dashboard.html",
        data=data,
        chart_filename=chart_filename,
        type_chart_filename=type_chart_filename,
        monthly_chart_filename=monthly_chart_filename,
        city_chart_filename=city_chart_filename,
        start_date=start_date,
        end_date=end_date
    )

@app.route("/customers")
def customers():
    # The customers.html table displays calculated fields such as spending,
    # orders, average_order_value and type, so pass the analysis summaries
    # rather than the raw customer CSV rows.
    customer_list = get_analysis()["customers"]
    return render_template("customers.html", customers=customer_list)


@app.route("/add-customer", methods=["GET", "POST"])
def add_customer():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        city = request.form.get("city", "").strip()

        if not name or not city:
            flash("Please enter both customer name and city.", "error")
            return redirect(url_for("add_customer"))

        customer_list = read_csv(CUSTOMERS_FILE)
        customer_id = next_id(customer_list, "customer_id", "CUST")

        customer_list.append({
            "customer_id": customer_id,
            "name": name,
            "city": city
        })
        write_csv(CUSTOMERS_FILE, customer_list, CUSTOMER_FIELDS)

        flash("Customer added successfully.", "success")
        return redirect(url_for("customers"))

    return render_template("customers.html", customers=get_analysis()["customers"])


@app.route("/customer/<customer_id>")
def customer_history(customer_id):
    customer_list = read_csv(CUSTOMERS_FILE)
    customer = next(
        (item for item in customer_list
         if item.get("customer_id") == customer_id),
        None
    )

    if customer is None:
        flash("Customer not found.", "error")
        return redirect(url_for("customers"))

    all_purchases = read_csv(PURCHASES_FILE)
    purchases = []

    for purchase in all_purchases:
        if purchase.get("customer_id") == customer_id:
            try:
                purchase["amount"] = float(purchase.get("amount", 0) or 0)
            except ValueError:
                purchase["amount"] = 0.0
            purchases.append(purchase)

    total_spending = sum(item["amount"] for item in purchases)
    total_purchases = len(purchases)
    average_spending = (
        total_spending / total_purchases if total_purchases else 0
    )
    highest_purchase = max(
        (item["amount"] for item in purchases), default=0
    )

    # Build the chart for this customer's purchase history.
    purchase_ids = [item.get("purchase_id", "") for item in purchases]
    amounts = [item["amount"] for item in purchases]

    plt.figure(figsize=(8, 4))
    if purchase_ids:
        plt.bar(purchase_ids, amounts)
        plt.xticks(rotation=30, ha="right")
    else:
        plt.text(0.5, 0.5, "No purchase history",
                 ha="center", va="center")
        plt.xticks([])
        plt.yticks([])

    plt.title("Customer Purchase History")
    plt.xlabel("Purchase ID")
    plt.ylabel("Amount (Rs.)")
    plt.tight_layout()

    chart_filename = f"history_{customer_id}.png"
    plt.savefig(os.path.join(STATIC_DIR, chart_filename))
    plt.close()

    return render_template(
        "customer_history.html",
        customer=customer,
        purchases=purchases,
        total_spending=total_spending,
        total_purchases=total_purchases,
        average_spending=average_spending,
        highest_purchase=highest_purchase,
        chart_filename=chart_filename
    )


# ---------------------------------------------------------
# PURCHASE ROUTES
# ---------------------------------------------------------

@app.route("/purchases")
def purchases():
    customer_list = read_csv(CUSTOMERS_FILE)
    customer_lookup = {
        item["customer_id"]: item.get("name", "")
        for item in customer_list
    }

    purchase_list = read_csv(PURCHASES_FILE)

    for purchase in purchase_list:
        purchase["customer_name"] = customer_lookup.get(
            purchase.get("customer_id", ""), "Unknown"
        )

    return render_template("purchases.html", purchases=purchase_list,
                           customers=customer_list)


@app.route("/add-purchase", methods=["GET", "POST"])
def add_purchase():
    customer_list = read_csv(CUSTOMERS_FILE)

    if request.method == "POST":
        customer_id = request.form.get("customer_id", "").strip()
        date_text = request.form.get("date", "").strip()
        amount_text = request.form.get("amount", "").strip()

        if not any(item.get("customer_id") == customer_id
                   for item in customer_list):
            flash("Please select a valid customer.", "error")
            return redirect(url_for("purchases"))

        try:
            amount = parse_amount(amount_text)
        except (ValueError, TypeError):
            flash("Enter a valid amount greater than zero.", "error")
            return redirect(url_for("purchases"))

        if not date_text:
            flash("Please enter the purchase date.", "error")
            return redirect(url_for("purchases"))

        purchase_list = read_csv(PURCHASES_FILE)
        purchase_id = next_id(purchase_list, "purchase_id", "PUR")

        purchase_list.append({
            "purchase_id": purchase_id,
            "customer_id": customer_id,
            "date": date_text,
            "amount": f"{amount:.2f}"
        })
        write_csv(PURCHASES_FILE, purchase_list, PURCHASE_FIELDS)

        flash("Purchase added successfully.", "success")
        return redirect(url_for("purchases"))

    return render_template("purchases.html",
                           purchases=read_csv(PURCHASES_FILE),
                           customers=customer_list)


@app.route("/edit-purchase/<purchase_id>", methods=["GET", "POST"])
def edit_purchase(purchase_id):
    purchase_list = read_csv(PURCHASES_FILE)
    purchase = next(
        (item for item in purchase_list
         if item.get("purchase_id") == purchase_id),
        None
    )

    if purchase is None:
        flash("Purchase not found.", "error")
        return redirect(url_for("purchases"))

    if request.method == "POST":
        date_text = request.form.get("date", "").strip()
        amount_text = request.form.get("amount", "").strip()

        try:
            amount = parse_amount(amount_text)
        except (ValueError, TypeError):
            flash("Enter a valid amount greater than zero.", "error")
            return redirect(url_for("edit_purchase",
                                    purchase_id=purchase_id))

        if not date_text:
            flash("Please enter the purchase date.", "error")
            return redirect(url_for("edit_purchase",
                                    purchase_id=purchase_id))

        purchase["date"] = date_text
        purchase["amount"] = f"{amount:.2f}"
        write_csv(PURCHASES_FILE, purchase_list, PURCHASE_FIELDS)

        flash("Purchase updated successfully.", "success")
        return redirect(url_for("purchases"))

    return render_template("edit_purchase.html", purchase=purchase)


@app.route("/delete-purchase/<purchase_id>", methods=["POST", "GET"])
def delete_purchase(purchase_id):
    purchase_list = read_csv(PURCHASES_FILE)
    updated_list = [
        item for item in purchase_list
        if item.get("purchase_id") != purchase_id
    ]

    if len(updated_list) == len(purchase_list):
        flash("Purchase not found.", "error")
    else:
        write_csv(PURCHASES_FILE, updated_list, PURCHASE_FIELDS)
        flash("Purchase deleted successfully.", "success")

    return redirect(url_for("purchases"))


# ---------------------------------------------------------
# CSV EXPORT ROUTES
# ---------------------------------------------------------

@app.route("/export-purchases")
def export_purchases():
    rows = read_csv(PURCHASES_FILE)
    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=PURCHASE_FIELDS)
    writer.writeheader()
    writer.writerows(rows)

    from io import BytesIO
    memory_file = BytesIO(output.getvalue().encode("utf-8"))
    memory_file.seek(0)

    return send_file(
        memory_file,
        mimetype="text/csv",
        as_attachment=True,
        download_name="purchases_report.csv"
    )


@app.route("/export-customers")
def export_customers():
    rows = get_analysis()["customers"]
    fields = [
        "customer_id", "name", "city", "orders",
        "spending", "average_order_value", "type", "tier"
    ]

    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)

    from io import BytesIO
    memory_file = BytesIO(output.getvalue().encode("utf-8"))
    memory_file.seek(0)

    return send_file(
        memory_file,
        mimetype="text/csv",
        as_attachment=True,
        download_name="customer_analysis_report.csv"
    )

@app.route("/export-filtered")
def export_filtered():

    data = get_analysis()

    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")

    filtered = []

    for purchase in data["purchases"]:
        purchase_date = datetime.strptime(
            purchase["date"], "%Y-%m-%d"
        ).date()

        if start_date:
            if purchase_date < datetime.strptime(start_date, "%Y-%m-%d").date():
                continue

        if end_date:
            if purchase_date > datetime.strptime(end_date, "%Y-%m-%d").date():
                continue

        filtered.append(purchase)

    output = io.StringIO()

    if filtered:
        writer = csv.DictWriter(output, fieldnames=filtered[0].keys())
        writer.writeheader()
        writer.writerows(filtered)

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=filtered_report.csv"
        }
    )

@app.route("/download-pdf")
def download_pdf():

    data = get_analysis()

    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")

    filtered = []

    for purchase in data["purchases"]:
        purchase_date = None

        for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
            try:
                purchase_date = datetime.strptime(
                    purchase["date"], fmt
                ).date()
                break
            except ValueError:
                continue

        if purchase_date is None:
            continue

        if start_date and purchase_date < datetime.strptime(
            start_date, "%Y-%m-%d"
        ).date():
            continue

        if end_date and purchase_date > datetime.strptime(
            end_date, "%Y-%m-%d"
        ).date():
            continue

        filtered.append(purchase)

    total_revenue = sum(float(p["amount"]) for p in filtered)
    total_orders = len(filtered)
    total_customers = len(set(p["customer_id"] for p in filtered))

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)

    styles = getSampleStyleSheet()
    elements = []

    elements.append(Paragraph(
    "CUSTOMER PURCHASE ANALYSIS SYSTEM",
    styles["Title"]
))

    elements.append(Paragraph(
    "Customer Sales and Purchase Summary",
        styles["Heading2"]
))

    elements.append(Spacer(1, 15))

    date_range = f"Report Period: {start_date or 'All'} to {end_date or 'All'}"

    elements.append(Paragraph(date_range, styles["Normal"]))
    elements.append(Paragraph(
    f"Generated On: {datetime.now().strftime('%d-%m-%Y %H:%M')}",
    styles["Normal"]
))

    elements.append(Spacer(1, 20))

    elements.append(Paragraph(
        f"Total Customers: {total_customers}", styles["Normal"]
    ))
    elements.append(Paragraph(
        f"Total Orders: {total_orders}", styles["Normal"]
    ))
    elements.append(Paragraph(
        f"Total Revenue: Rs. {total_revenue:.2f}", styles["Normal"]
    ))

    elements.append(Spacer(1, 20))

    table_data = [["Purchase ID", "Customer ID", "Date", "Amount"]]

    for p in filtered:
        table_data.append([
            p["purchase_id"],
            p["customer_id"],
            p["date"],
            p["amount"]
        ])

    table = Table(table_data, repeatRows=1)

    table.setStyle([
    ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
    ("ROWBACKGROUNDS", (0, 1), (-1, -1),
     [colors.whitesmoke, colors.lightgrey]),
    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
    ("PADDING", (0, 0), (-1, -1), 8),
])

    elements.append(table)

    doc.build(elements)
    buffer.seek(0)

    return Response(
        buffer.getvalue(),
        mimetype="application/pdf",
        headers={
            "Content-Disposition":
            "attachment; filename=customer_report.pdf"
        }
    )
# ---------------------------------------------------------
# START THE APPLICATION
# ---------------------------------------------------------

if __name__ == "__main__":
    prepare_files()
    app.run(debug=True)

# _________
#Log out
#__________
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))