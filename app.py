
from flask import (
    Flask, render_template, request,
    abort, redirect, url_for, session, flash
)
from db import get_connection
from flask_wtf.csrf import CSRFProtect
from datetime import date
from decimal import Decimal, InvalidOperation
from functools import wraps
from psycopg.rows import dict_row
from psycopg.errors import (
    UniqueViolation,
    ForeignKeyViolation,
    CheckViolation,
    StringDataRightTruncation,
    NumericValueOutOfRange,
    RaiseException
)
import os


# =========================================
# APPLICATION CONFIGURATION
# =========================================

app = Flask(__name__)

app.secret_key = os.environ.get("SECRET_KEY")

if not app.secret_key:
    raise RuntimeError("SECRET_KEY is missing from .env")

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE") == "true"
)


# =========================================
csrf = CSRFProtect(app)

# ACCESS CONTROL
# =========================================

def login_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if "user_id" not in session:
            return redirect(url_for("login"))

        return function(*args, **kwargs)

    return wrapper


def roles_required(*allowed_roles):

    def decorator(function):

        @wraps(function)
        def wrapper(*args, **kwargs):

            if "user_id" not in session:
                return redirect(url_for("login"))

            if session.get("role") not in allowed_roles:
                abort(403)

            return function(*args, **kwargs)

        return wrapper

    return decorator


# =========================================
# LOGIN
# =========================================

@app.route("/")
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        if not email or not password:

            return render_template(
                "login.html",
                error="Please enter your email and password.",
                email=email
            )

        if len(password.encode("utf-8")) > 72:

            return render_template(
                "login.html",
                error="Incorrect email or password.",
                email=email
            )

        with get_connection() as conn:
            with conn.cursor() as cur:

                cur.execute("""
                    SELECT u.user_id,
                           u.full_name,
                           u.email,
                           r.role_name
                    FROM users u
                    JOIN roles r
                        ON u.role_id = r.role_id
                    WHERE LOWER(u.email) = LOWER(%s)
                    AND u.password_hash =
                        crypt(%s, u.password_hash)
                """, (email, password))

                user = cur.fetchone()

        if user:

            session.clear()

            session["user_id"] = user[0]
            session["full_name"] = user[1]
            session["email"] = user[2]
            session["role"] = user[3]

            return redirect(url_for("dashboard"))

        return render_template(
            "login.html",
            error="Incorrect email or password.",
            email=email
        )

    if "user_id" in session:
        return redirect(url_for("dashboard"))

    return render_template("login.html")


# =========================================
# USER REGISTRATION
# =========================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        role = request.form.get("role", "")
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not full_name or not email or not password:

            return render_template(
                "register.html",
                error="Please complete all required fields."
            )

        if len(full_name) > 100:

            return render_template(
                "register.html",
                error="Full name is too long."
            )

        if (
            email.count("@") != 1
            or not email.split("@")[0]
            or "." not in email.split("@")[-1]
            or any(char.isspace() for char in email)
            or len(email) > 254
        ):

            return render_template(
                "register.html",
                error="Please enter a valid email address."
            )

        if role not in ["Donor", "Beneficiary"]:

            return render_template(
                "register.html",
                error="Please select a valid account type."
            )

        if len(password) < 8:

            return render_template(
                "register.html",
                error="Password must contain at least 8 characters."
            )

        if len(password.encode("utf-8")) > 72:

            return render_template(
                "register.html",
                error="Password is too long."
            )

        if password != confirm_password:

            return render_template(
                "register.html",
                error="Passwords do not match."
            )

        try:

            with get_connection() as conn:
                with conn.cursor() as cur:

                    cur.execute("""
                        SELECT user_id
                        FROM users
                        WHERE LOWER(email) = LOWER(%s)
                    """, (email,))

                    if cur.fetchone():

                        return render_template(
                            "register.html",
                            error="This email is already registered."
                        )

                    cur.execute("""
                        SELECT role_id
                        FROM roles
                        WHERE role_name = %s
                    """, (role,))

                    role_data = cur.fetchone()

                    if not role_data:

                        return render_template(
                            "register.html",
                            error="Account type is unavailable."
                        )

                    cur.execute("""
                        INSERT INTO users (
                            role_id,
                            full_name,
                            email,
                            password_hash,
                            phone,
                            address
                        )
                        VALUES (
                            %s, %s, %s,
                            crypt(%s, gen_salt('bf', 12)),
                            %s, %s
                        )
                    """, (
                        role_data[0],
                        full_name,
                        email,
                        password,
                        phone,
                        address
                    ))

                    conn.commit()

        except UniqueViolation:

            return render_template(
                "register.html",
                error="This email is already registered."
            )

        except StringDataRightTruncation:

            return render_template(
                "register.html",
                error="One or more fields are too long."
            )

        return redirect(url_for("login"))

    return render_template("register.html")


# =========================================
# LOGOUT
# =========================================

@app.route("/logout", methods=["POST"])
@login_required
def logout():

    session.clear()

    return redirect(url_for("login"))


# =========================================
# DASHBOARD
# =========================================

@app.route("/dashboard")
@login_required
def dashboard():

    selected_bank = request.args.get("bank_id", type=int)

    start_date = request.args.get("start_date", "")
    end_date = request.args.get("end_date", "")

    try:

        start = date.fromisoformat(start_date) if start_date else None
        end = date.fromisoformat(end_date) if end_date else None

    except ValueError:

        abort(400, description="Invalid date format.")

    if start and end and start > end:

        abort(
            400,
            description="End date cannot be earlier than start date."
        )

    with get_connection() as conn:
        with conn.cursor() as cur:

            cur.execute("SELECT COUNT(*) FROM users")
            total_users = cur.fetchone()[0]

            cur.execute("SELECT COUNT(*) FROM food_banks")
            total_banks = cur.fetchone()[0]

            cur.execute("SELECT COUNT(*) FROM donations")
            total_donations = cur.fetchone()[0]

            cur.execute("SELECT COUNT(*) FROM food_requests")
            total_requests = cur.fetchone()[0]

            cur.execute("""
                SELECT COALESCE(SUM(i.available_quantity), 0)
                FROM inventory i
                JOIN donations d
                    ON i.donation_id = d.donation_id
                WHERE d.status = 'Accepted'
            """)

            total_inventory = cur.fetchone()[0]

            cur.execute("SELECT COUNT(*) FROM distributions")
            total_distributions = cur.fetchone()[0]

            cur.execute("""
                SELECT bank_id, bank_name
                FROM food_banks
                ORDER BY bank_name
            """)

            bank_options = cur.fetchall()

            if selected_bank is not None:

                valid_banks = [bank[0] for bank in bank_options]

                if selected_bank not in valid_banks:
                    abort(400, description="Invalid food bank.")

            query = """
                SELECT b.bank_name,
                       COALESCE(SUM(d.quantity_kg), 0)
                FROM food_banks b
                LEFT JOIN donations d
                    ON b.bank_id = d.bank_id
                    AND d.status = 'Accepted'
            """

            params = []

            if start:
                query += " AND d.donation_date >= %s"
                params.append(start)

            if end:
                query += " AND d.donation_date <= %s"
                params.append(end)

            if selected_bank is not None:
                query += " WHERE b.bank_id = %s"
                params.append(selected_bank)

            query += """
                GROUP BY b.bank_id, b.bank_name
                ORDER BY b.bank_name
            """

            cur.execute(query, params)

            bank_data = cur.fetchall()

            cur.execute("""
                SELECT status, COUNT(*)
                FROM food_requests
                GROUP BY status
                ORDER BY status
            """)

            request_data = cur.fetchall()

            cur.execute("""
                SELECT d.food_name,
                       SUM(i.available_quantity)
                FROM inventory i
                JOIN donations d
                    ON i.donation_id = d.donation_id
                WHERE d.status = 'Accepted'
                GROUP BY d.food_name
                ORDER BY d.food_name
            """)

            inventory_data = cur.fetchall()

    return render_template(
        "dashboard.html",
        total_users=total_users,
        total_banks=total_banks,
        total_donations=total_donations,
        total_requests=total_requests,
        total_inventory=total_inventory,
        total_distributions=total_distributions,
        bank_labels=[row[0] for row in bank_data],
        bank_values=[float(row[1]) for row in bank_data],
        request_labels=[row[0] for row in request_data],
        request_values=[row[1] for row in request_data],
        inventory_labels=[row[0] for row in inventory_data],
        inventory_values=[float(row[1]) for row in inventory_data],
        bank_options=bank_options,
        selected_bank=selected_bank,
        start_date=start_date,
        end_date=end_date
    )


# =========================================
# USERS MANAGEMENT
# =========================================



# =========================================
# FOOD BANK FORM VALIDATION
# =========================================

def validate_food_bank():

    bank_name = request.form.get("bank_name", "").strip()
    location = request.form.get("location", "").strip()
    phone = request.form.get("phone", "").strip()
    capacity = request.form.get("capacity_kg", "").strip()

    if not bank_name or not location or not capacity:

        raise ValueError(
            "Please complete all required fields."
        )

    try:
        capacity_kg = Decimal(capacity)

    except InvalidOperation:
        raise ValueError("Please enter a valid storage capacity.")

    if not capacity_kg.is_finite():
        raise ValueError("Please enter a valid storage capacity.")

    if capacity_kg < Decimal("0.01"):
        raise ValueError("Storage capacity must be at least 0.01 kg.")

    try:
        rounded_capacity = capacity_kg.quantize(Decimal("0.01"))

    except InvalidOperation:
        raise ValueError("Storage capacity is too large.")

    if capacity_kg != rounded_capacity:
        raise ValueError("Capacity must have at most two decimal places.")

    return bank_name, location, phone, capacity_kg


# =========================================
# FOOD BANKS - READ
# =========================================

@app.route("/food-banks")
@roles_required("Admin", "Employee")
def food_banks():

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:

            cur.execute("""
                SELECT bank_id, bank_name,
                       location, phone, capacity_kg
                FROM food_banks
                ORDER BY bank_id
            """)

            banks = cur.fetchall()

    return render_template(
        "food_banks.html",
        banks=banks,
        edit_bank=None
    )


# =========================================
# FOOD BANKS - CREATE
# =========================================

@app.route("/food-banks/add", methods=["POST"])
@roles_required("Admin", "Employee")
def add_food_bank():

    try:

        bank_data = validate_food_bank()

        with get_connection() as conn:
            with conn.cursor() as cur:

                cur.execute("""
                    INSERT INTO food_banks (
                        bank_name, location,
                        phone, capacity_kg
                    )
                    VALUES (%s, %s, %s, %s)
                """, bank_data)

                conn.commit()

        flash("Food bank registered successfully!", "success")

    except ValueError as error:
        flash(str(error), "error")

    except UniqueViolation:
        flash("This food bank already exists.", "error")

    except (
        CheckViolation,
        StringDataRightTruncation,
        NumericValueOutOfRange
    ):
        flash("Invalid food bank information.", "error")

    return redirect(url_for("food_banks"))


# =========================================
# FOOD BANKS - UPDATE
# =========================================

@app.route(
    "/food-banks/edit/<int:bank_id>",
    methods=["GET", "POST"]
)
@roles_required("Admin", "Employee")
def edit_food_bank(bank_id):

    if request.method == "POST":

        try:

            bank_data = validate_food_bank()

            with get_connection() as conn:
                with conn.cursor() as cur:

                    cur.execute("""
                        UPDATE food_banks
                        SET bank_name = %s,
                            location = %s,
                            phone = %s,
                            capacity_kg = %s
                        WHERE bank_id = %s
                    """, (*bank_data, bank_id))

                    if cur.rowcount == 0:
                        abort(404)

                    conn.commit()

            flash("Food bank updated successfully!", "success")

            return redirect(url_for("food_banks"))

        except ValueError as error:
            flash(str(error), "error")

        except UniqueViolation:
            flash("A food bank with these details already exists.", "error")

        except (
            CheckViolation,
            StringDataRightTruncation,
            NumericValueOutOfRange
        ):
            flash("Invalid food bank information.", "error")

        return redirect(
            url_for("edit_food_bank", bank_id=bank_id)
        )

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:

            cur.execute("""
                SELECT bank_id, bank_name,
                       location, phone, capacity_kg
                FROM food_banks
                WHERE bank_id = %s
            """, (bank_id,))

            edit_bank = cur.fetchone()

            if not edit_bank:
                abort(404)

            cur.execute("""
                SELECT bank_id, bank_name,
                       location, phone, capacity_kg
                FROM food_banks
                ORDER BY bank_id
            """)

            banks = cur.fetchall()

    return render_template(
        "food_banks.html",
        banks=banks,
        edit_bank=edit_bank
    )


# =========================================
# FOOD BANKS - DELETE
# =========================================

@app.route(
    "/food-banks/delete/<int:bank_id>",
    methods=["POST"]
)
@roles_required("Admin", "Employee")
def delete_food_bank(bank_id):

    try:

        with get_connection() as conn:
            with conn.cursor() as cur:

                cur.execute("""
                    SELECT bank_id
                    FROM food_banks
                    WHERE bank_id = %s
                    FOR UPDATE
                """, (bank_id,))

                if not cur.fetchone():
                    abort(404)

                cur.execute("""
                    SELECT
                        EXISTS (
                            SELECT 1
                            FROM donations
                            WHERE bank_id = %s
                        )
                        OR
                        EXISTS (
                            SELECT 1
                            FROM food_requests
                            WHERE bank_id = %s
                        )
                """, (bank_id, bank_id))

                if cur.fetchone()[0]:

                    flash(
                        "Cannot delete this food bank because "
                        "it has related donations or food requests.",
                        "error"
                    )

                    return redirect(url_for("food_banks"))

                cur.execute("""
                    DELETE FROM food_banks
                    WHERE bank_id = %s
                """, (bank_id,))

                conn.commit()

        flash("Food bank deleted successfully!", "success")

    except ForeignKeyViolation:

        flash(
            "Cannot delete this food bank because "
            "other database records depend on it.",
            "error"
        )

    return redirect(url_for("food_banks"))


# =========================================
# FOOD CATEGORIES - VALIDATION
# =========================================

def validate_category():

    category_name = request.form.get(
        "category_name", ""
    ).strip()

    description = request.form.get(
        "description", ""
    ).strip()

    if not category_name:
        raise ValueError("Please enter a category name.")

    return category_name, description


def get_categories(cur):

    cur.execute("""
        SELECT c.category_id,
               c.category_name,
               c.description,
               COUNT(d.donation_id) AS donation_count
        FROM food_categories c
        LEFT JOIN donations d
            ON c.category_id = d.category_id
        GROUP BY c.category_id,
                 c.category_name,
                 c.description
        ORDER BY c.category_id
    """)

    return cur.fetchall()


# =========================================
# FOOD CATEGORIES - READ
# =========================================

@app.route("/categories")
@roles_required("Admin", "Employee")
def categories():

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:

            category_records = get_categories(cur)

    return render_template(
        "categories.html",
        categories=category_records,
        edit_category=None
    )


# =========================================
# FOOD CATEGORIES - CREATE
# =========================================

@app.route("/categories/add", methods=["POST"])
@roles_required("Admin", "Employee")
def add_category():

    try:

        category_name, description = validate_category()

        with get_connection() as conn:
            with conn.cursor() as cur:

                cur.execute("""
                    LOCK TABLE food_categories
                    IN SHARE ROW EXCLUSIVE MODE
                """)

                cur.execute("""
                    SELECT category_id
                    FROM food_categories
                    WHERE LOWER(category_name) = LOWER(%s)
                """, (category_name,))

                if cur.fetchone():
                    raise ValueError("This food category already exists.")

                cur.execute("""
                    INSERT INTO food_categories (
                        category_name, description
                    )
                    VALUES (%s, %s)
                """, (category_name, description))

                conn.commit()

        flash("Food category added successfully!", "success")

    except ValueError as error:
        flash(str(error), "error")

    except UniqueViolation:
        flash("This food category already exists.", "error")

    except (CheckViolation, StringDataRightTruncation):
        flash("Invalid category information or field length.", "error")

    return redirect(url_for("categories"))


# =========================================
# FOOD CATEGORIES - UPDATE
# =========================================

@app.route(
    "/categories/edit/<int:category_id>",
    methods=["GET", "POST"]
)
@roles_required("Admin", "Employee")
def edit_category(category_id):

    if request.method == "POST":

        try:

            category_name, description = validate_category()

            with get_connection() as conn:
                with conn.cursor() as cur:

                    cur.execute("""
                        LOCK TABLE food_categories
                        IN SHARE ROW EXCLUSIVE MODE
                    """)

                    cur.execute("""
                        SELECT category_id
                        FROM food_categories
                        WHERE LOWER(category_name) = LOWER(%s)
                        AND category_id != %s
                    """, (category_name, category_id))

                    if cur.fetchone():

                        raise ValueError(
                            "Another category already uses this name."
                        )

                    cur.execute("""
                        UPDATE food_categories
                        SET category_name = %s,
                            description = %s
                        WHERE category_id = %s
                    """, (
                        category_name,
                        description,
                        category_id
                    ))

                    if cur.rowcount == 0:
                        abort(404)

                    conn.commit()

            flash("Food category updated successfully!", "success")

            return redirect(url_for("categories"))

        except ValueError as error:
            flash(str(error), "error")

        except UniqueViolation:
            flash("This category name already exists.", "error")

        except (CheckViolation, StringDataRightTruncation):
            flash("Invalid category information or field length.", "error")

        return redirect(
            url_for("edit_category", category_id=category_id)
        )

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:

            cur.execute("""
                SELECT category_id,
                       category_name,
                       description
                FROM food_categories
                WHERE category_id = %s
            """, (category_id,))

            selected_category = cur.fetchone()

            if not selected_category:
                abort(404)

            category_records = get_categories(cur)

    return render_template(
        "categories.html",
        categories=category_records,
        edit_category=selected_category
    )


# =========================================
# FOOD CATEGORIES - DELETE
# =========================================

@app.route(
    "/categories/delete/<int:category_id>",
    methods=["POST"]
)
@roles_required("Admin", "Employee")
def delete_category(category_id):

    try:

        with get_connection() as conn:
            with conn.cursor() as cur:

                cur.execute("""
                    SELECT category_id
                    FROM food_categories
                    WHERE category_id = %s
                    FOR UPDATE
                """, (category_id,))

                if not cur.fetchone():
                    abort(404)

                cur.execute("""
                    SELECT EXISTS (
                        SELECT 1
                        FROM donations
                        WHERE category_id = %s
                    )
                """, (category_id,))

                if cur.fetchone()[0]:

                    flash(
                        "Cannot delete this category because "
                        "it has associated donations.",
                        "error"
                    )

                    return redirect(url_for("categories"))

                cur.execute("""
                    DELETE FROM food_categories
                    WHERE category_id = %s
                """, (category_id,))

                conn.commit()

        flash("Food category deleted successfully!", "success")

    except ForeignKeyViolation:

        flash(
            "Cannot delete this category because "
            "other database records depend on it.",
            "error"
        )

    return redirect(url_for("categories"))


# =========================================
# DONATIONS - HELPER FUNCTIONS
# =========================================

def is_staff():

    return session.get("role") in ["Admin", "Employee"]


def validate_donation(cur, original_date=None):

    food_name = request.form.get("food_name", "").strip()

    quantity = request.form.get("quantity_kg", "").strip()

    category_id = request.form.get("category_id", type=int)

    bank_id = request.form.get("bank_id", type=int)

    expiry = request.form.get("expiry_date", "").strip()

    if is_staff():
        donor_id = request.form.get("donor_id", type=int)
    else:
        donor_id = session["user_id"]

    if not all([
        food_name, quantity, category_id,
        bank_id, expiry, donor_id
    ]):
        raise ValueError("Please complete all required fields.")

    # Validate quantity

    try:
        quantity_kg = Decimal(quantity)

    except InvalidOperation:
        raise ValueError("Please enter a valid quantity.")

    if not quantity_kg.is_finite():
        raise ValueError("Please enter a valid quantity.")

    if quantity_kg < Decimal("0.01"):
        raise ValueError("Quantity must be at least 0.01 kg.")

    try:
        rounded_quantity = quantity_kg.quantize(Decimal("0.01"))

    except InvalidOperation:
        raise ValueError("The entered quantity is too large.")

    if quantity_kg != rounded_quantity:
        raise ValueError("Quantity must have at most two decimal places.")

    # Validate expiry date

    try:
        expiry_date = date.fromisoformat(expiry)

    except ValueError:
        raise ValueError("Please enter a valid expiry date.")

    cur.execute("SELECT CURRENT_DATE AS today")

    today = cur.fetchone()["today"]

    if expiry_date < today:
        raise ValueError("Expired food cannot be submitted.")

    if original_date and expiry_date < original_date:
        raise ValueError("Expiry cannot be before the donation date.")

    # Validate donor

    cur.execute("""
        SELECT u.user_id
        FROM users u
        JOIN roles r ON u.role_id = r.role_id
        WHERE u.user_id = %s
        AND r.role_name = 'Donor'
    """, (donor_id,))

    if not cur.fetchone():
        raise ValueError("Please select a valid donor.")

    # Validate category

    cur.execute("""
        SELECT category_id
        FROM food_categories
        WHERE category_id = %s
    """, (category_id,))

    if not cur.fetchone():
        raise ValueError("Please select a valid food category.")

    # Validate food bank

    cur.execute("""
        SELECT bank_id
        FROM food_banks
        WHERE bank_id = %s
    """, (bank_id,))

    if not cur.fetchone():
        raise ValueError("Please select a valid food bank.")

    return (
        donor_id,
        bank_id,
        category_id,
        food_name,
        quantity_kg,
        expiry_date
    )


def get_donation_records(cur):

    query = """
        SELECT
            d.donation_id,
            d.donor_id,
            d.bank_id,
            d.category_id,
            d.food_name,
            d.quantity_kg,
            d.donation_date,
            d.expiry_date,
            d.status,
            u.full_name AS donor_name,
            b.bank_name,
            c.category_name
        FROM donations d
        JOIN users u
            ON d.donor_id = u.user_id
        JOIN food_banks b
            ON d.bank_id = b.bank_id
        JOIN food_categories c
            ON d.category_id = c.category_id
    """

    params = []

    if not is_staff():

        query += " WHERE d.donor_id = %s"

        params.append(session["user_id"])

    query += " ORDER BY d.donation_id DESC"

    cur.execute(query, params)

    return cur.fetchall()


def get_donation_options(cur):

    cur.execute("""
        SELECT category_id, category_name
        FROM food_categories
        ORDER BY category_name
    """)

    category_records = cur.fetchall()

    cur.execute("""
        SELECT bank_id, bank_name
        FROM food_banks
        ORDER BY bank_name
    """)

    bank_records = cur.fetchall()

    donor_records = []

    if is_staff():

        cur.execute("""
            SELECT u.user_id, u.full_name
            FROM users u
            JOIN roles r ON u.role_id = r.role_id
            WHERE r.role_name = 'Donor'
            ORDER BY u.full_name
        """)

        donor_records = cur.fetchall()

    return category_records, bank_records, donor_records


def get_donation(cur, donation_id, lock=False):

    query = """
        SELECT donation_id,
               donor_id,
               bank_id,
               category_id,
               food_name,
               quantity_kg,
               donation_date,
               expiry_date,
               status
        FROM donations
        WHERE donation_id = %s
    """

    if lock:
        query += " FOR UPDATE"

    cur.execute(query, (donation_id,))

    donation = cur.fetchone()

    if not donation:
        abort(404)

    if not is_staff():

        if donation["donor_id"] != session["user_id"]:
            abort(403)

    return donation


def render_donations_page(cur, edit_record=None):

    donation_records = get_donation_records(cur)

    category_records, bank_records, donor_records = (
        get_donation_options(cur)
    )

    cur.execute("SELECT CURRENT_DATE AS today")

    today = cur.fetchone()["today"]

    return render_template(
        "donations.html",
        donations=donation_records,
        categories=category_records,
        banks=bank_records,
        donors=donor_records,
        edit_donation=edit_record,
        today=today
    )


# =========================================
# DONATIONS - READ
# =========================================

@app.route("/donations")
@roles_required("Admin", "Employee", "Donor")
def donations():

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:

            return render_donations_page(cur)


# =========================================
# DONATIONS - CREATE
# =========================================

@app.route("/donations/add", methods=["POST"])
@roles_required("Admin", "Employee", "Donor")
def add_donation():

    try:

        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:

                donation_data = validate_donation(cur)

                cur.execute("""
                    INSERT INTO donations (
                        donor_id,
                        bank_id,
                        category_id,
                        food_name,
                        quantity_kg,
                        expiry_date,
                        status
                    )
                    VALUES (
                        %s, %s, %s,
                        %s, %s, %s,
                        'Pending'
                    )
                """, donation_data)

                conn.commit()

        flash(
            "Donation submitted successfully! Awaiting approval.",
            "success"
        )

    except ValueError as error:

        flash(str(error), "error")

    except ForeignKeyViolation:

        flash(
            "The selected donor, category or food bank is unavailable.",
            "error"
        )

    except (
        CheckViolation,
        StringDataRightTruncation,
        NumericValueOutOfRange
    ):

        flash(
            "Invalid donation information. Please check your entries.",
            "error"
        )

    return redirect(url_for("donations"))


# =========================================
# DONATIONS - UPDATE
# =========================================

@app.route(
    "/donations/edit/<int:donation_id>",
    methods=["GET", "POST"]
)
@roles_required("Admin", "Employee", "Donor")
def edit_donation(donation_id):

    if request.method == "POST":

        try:

            with get_connection() as conn:
                with conn.cursor(row_factory=dict_row) as cur:

                    donation = get_donation(
                        cur,
                        donation_id,
                        lock=True
                    )

                    if donation["status"] != "Pending":

                        flash(
                            "Only pending donations can be edited.",
                            "error"
                        )

                        return redirect(url_for("donations"))

                    donation_data = validate_donation(
                        cur,
                        original_date=donation["donation_date"]
                    )

                    cur.execute("""
                        UPDATE donations
                        SET donor_id = %s,
                            bank_id = %s,
                            category_id = %s,
                            food_name = %s,
                            quantity_kg = %s,
                            expiry_date = %s
                        WHERE donation_id = %s
                        AND status = 'Pending'
                    """, (*donation_data, donation_id))

                    if cur.rowcount == 0:
                        raise ValueError("Donation is no longer editable.")

                    conn.commit()

            flash(
                "Donation updated successfully!",
                "success"
            )

            return redirect(url_for("donations"))

        except ValueError as error:

            flash(str(error), "error")

        except ForeignKeyViolation:

            flash(
                "The selected donor, category or food bank is unavailable.",
                "error"
            )

        except (
            CheckViolation,
            StringDataRightTruncation,
            NumericValueOutOfRange
        ):

            flash("Invalid donation information.", "error")

        return redirect(
            url_for(
                "edit_donation",
                donation_id=donation_id
            )
        )

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:

            donation = get_donation(cur, donation_id)

            if donation["status"] != "Pending":

                flash(
                    "Only pending donations can be edited.",
                    "error"
                )

                return redirect(url_for("donations"))

            return render_donations_page(
                cur,
                edit_record=donation
            )


# =========================================
# DONATIONS - DELETE
# =========================================

@app.route(
    "/donations/delete/<int:donation_id>",
    methods=["POST"]
)
@roles_required("Admin", "Employee", "Donor")
def delete_donation(donation_id):

    try:

        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:

                donation = get_donation(
                    cur,
                    donation_id,
                    lock=True
                )

                if donation["status"] != "Pending":

                    flash(
                        "Only pending donations can be deleted.",
                        "error"
                    )

                    return redirect(url_for("donations"))

                cur.execute("""
                    SELECT inventory_id
                    FROM inventory
                    WHERE donation_id = %s
                """, (donation_id,))

                if cur.fetchone():

                    flash(
                        "This donation is associated with inventory "
                        "and cannot be deleted.",
                        "error"
                    )

                    return redirect(url_for("donations"))

                cur.execute("""
                    DELETE FROM donations
                    WHERE donation_id = %s
                    AND status = 'Pending'
                """, (donation_id,))

                conn.commit()

        flash(
            "Donation deleted successfully!",
            "success"
        )

    except ForeignKeyViolation:

        flash(
            "Cannot delete this donation because "
            "other records depend on it.",
            "error"
        )

    return redirect(url_for("donations"))


# =========================================
# DONATIONS - ACCEPT OR REJECT
# =========================================

@app.route(
    "/donations/status/<int:donation_id>",
    methods=["POST"]
)
@roles_required("Admin", "Employee")
def update_donation_status(donation_id):

    new_status = request.form.get("status", "")

    if new_status not in ["Accepted", "Rejected"]:

        flash("Invalid donation status.", "error")

        return redirect(url_for("donations"))

    try:

        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:

                # Lock the donation during approval

                donation = get_donation(
                    cur,
                    donation_id,
                    lock=True
                )

                if donation["status"] != "Pending":

                    flash(
                        "This donation has already been finalized.",
                        "error"
                    )

                    return redirect(url_for("donations"))

                if new_status == "Accepted":

                    cur.execute("SELECT CURRENT_DATE AS today")

                    today = cur.fetchone()["today"]

                    if donation["expiry_date"] < today:

                        flash(
                            "Expired food cannot be accepted.",
                            "error"
                        )

                        return redirect(url_for("donations"))

                    # Lock the food bank to serialize approvals

                    cur.execute("""
                        SELECT capacity_kg
                        FROM food_banks
                        WHERE bank_id = %s
                        FOR UPDATE
                    """, (donation["bank_id"],))

                    bank = cur.fetchone()

                    if not bank:

                        raise ValueError(
                            "The selected food bank is unavailable."
                        )

                    # Calculate current stored food quantity

                    cur.execute("""
                        SELECT COALESCE(
                            SUM(i.available_quantity), 0
                        ) AS stored_quantity
                        FROM inventory i
                        JOIN donations d
                            ON i.donation_id = d.donation_id
                        WHERE d.bank_id = %s
                        AND d.status = 'Accepted'
                    """, (donation["bank_id"],))

                    stored_quantity = (
                        cur.fetchone()["stored_quantity"]
                    )

                    new_total = (
                        stored_quantity +
                        donation["quantity_kg"]
                    )

                    if new_total > bank["capacity_kg"]:

                        flash(
                            "Insufficient storage capacity "
                            "at this food bank.",
                            "error"
                        )

                        return redirect(url_for("donations"))

                # Existing database trigger adds accepted
                # donations to inventory automatically

                cur.execute("""
                    UPDATE donations
                    SET status = %s
                    WHERE donation_id = %s
                    AND status = 'Pending'
                """, (new_status, donation_id))

                if cur.rowcount == 0:

                    raise ValueError(
                        "This donation has already been finalized."
                    )

                # Verify that the inventory trigger worked

                if new_status == "Accepted":

                    cur.execute("""
                        SELECT available_quantity
                        FROM inventory
                        WHERE donation_id = %s
                    """, (donation_id,))

                    inventory_record = cur.fetchone()

                    if (
                        not inventory_record
                        or inventory_record["available_quantity"]
                        != donation["quantity_kg"]
                    ):

                        raise ValueError(
                            "Inventory integration failed. "
                            "The donation was not accepted."
                        )

                conn.commit()

        if new_status == "Accepted":

            flash(
                "Donation accepted and added to inventory!",
                "success"
            )

        else:

            flash(
                "Donation rejected successfully.",
                "success"
            )

    except ValueError as error:

        flash(str(error), "error")

    except (
        CheckViolation,
        ForeignKeyViolation,
        UniqueViolation,
        NumericValueOutOfRange,
        RaiseException
    ):

        flash(
            "The donation could not be finalized. "
            "Please check the database records.",
            "error"
        )

    return redirect(url_for("donations"))


# =========================================
# INVENTORY
# =========================================



# =========================================
# FOOD REQUESTS
# =========================================



# =========================================
# DISTRIBUTIONS
# =========================================



# =========================================
# REPORTS
# =========================================



# =========================================
# START APPLICATION
# =========================================



# =========================================
# SHARED DATABASE HELPERS
# =========================================

def fetch_records(cur, sql, params=()):
    cur.execute(sql, params)
    return cur.fetchall()


def fetch_value(cur, sql, params=()):
    cur.execute(sql, params)
    row = cur.fetchone()
    return next(iter(row.values())) if row else None


def positive_quantity(field):
    try:
        quantity = Decimal(request.form.get(field, ""))
        if not quantity.is_finite():
            raise ValueError()
        if quantity < Decimal("0.01"):
            raise ValueError()
        if quantity != quantity.quantize(Decimal("0.01")):
            raise ValueError()
        return quantity
    except (InvalidOperation, ValueError):
        raise ValueError("Enter a positive quantity with at most two decimal places.")


def bank_choices(cur):
    return fetch_records(cur, """
        SELECT bank_id, bank_name
        FROM food_banks
        ORDER BY bank_name
    """)


def role_users(cur, role):
    return fetch_records(cur, """
        SELECT u.user_id, u.full_name
        FROM users u
        JOIN roles r ON r.role_id = u.role_id
        WHERE r.role_name = %s
        ORDER BY u.full_name
    """, (role,))


@app.before_request
def refresh_current_user():
    if "user_id" not in session:
        return

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("""
                SELECT u.full_name, u.email, r.role_name
                FROM users u
                JOIN roles r ON r.role_id = u.role_id
                WHERE u.user_id = %s
            """, (session["user_id"],))
            user = cur.fetchone()

    if not user:
        session.clear()
        return redirect(url_for("login"))

    session["full_name"] = user["full_name"]
    session["email"] = user["email"]
    session["role"] = user["role_name"]


# =========================================
# INVENTORY
# =========================================

def inventory_records(cur):
    records = fetch_records(cur, """
        SELECT i.inventory_id,
               d.food_name,
               d.category_id,
               c.category_name,
               d.bank_id,
               b.bank_name,
               d.quantity_kg,
               COALESCE(x.distributed_quantity, 0)
                   AS distributed_quantity,
               i.available_quantity,
               d.expiry_date,
               d.expiry_date - CURRENT_DATE
                   AS days_remaining
        FROM inventory i
        JOIN donations d ON d.donation_id = i.donation_id
        JOIN food_categories c ON c.category_id = d.category_id
        JOIN food_banks b ON b.bank_id = d.bank_id
        LEFT JOIN (
            SELECT inventory_id,
                   SUM(distributed_quantity) AS distributed_quantity
            FROM distributions
            GROUP BY inventory_id
        ) x ON x.inventory_id = i.inventory_id
        WHERE d.status = 'Accepted'
        ORDER BY d.expiry_date, i.inventory_id
    """)

    for item in records:
        quantity = item["available_quantity"]
        days = item["days_remaining"]

        item["is_low_stock"] = (
            0 < quantity < 10 and days >= 0
        )

        item["is_expiring"] = (
            quantity > 0 and 0 <= days <= 7
        )

        if quantity == 0:
            item["stock_status"] = "Empty"
        elif days < 0:
            item["stock_status"] = "Expired"
        elif item["is_expiring"]:
            item["stock_status"] = "Expiring"
        elif item["is_low_stock"]:
            item["stock_status"] = "Low Stock"
        else:
            item["stock_status"] = "Available"

    return records


@app.route("/inventory")
@roles_required("Admin", "Employee")
def inventory():
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            records = inventory_records(cur)
            banks = bank_choices(cur)

            categories = fetch_records(cur, """
                SELECT category_id, category_name
                FROM food_categories
                ORDER BY category_name
            """)

    return render_template(
        "inventory.html",
        inventory=records,
        banks=banks,
        categories=categories,
        total_items=len(records),
        total_available=sum(
            x["available_quantity"] for x in records
            if x["days_remaining"] >= 0
        ),
        total_distributed=sum(
            x["distributed_quantity"] for x in records
        ),
        low_stock_count=sum(
            x["is_low_stock"] for x in records
        ),
        expiring_count=sum(
            x["is_expiring"] for x in records
        ),
        expired_count=sum(
            x["stock_status"] == "Expired" for x in records
        )
    )


# =========================================
# FOOD REQUESTS
# =========================================

REQUEST_SQL = """
    SELECT r.request_id,
           r.beneficiary_id,
           u.full_name AS beneficiary_name,
           r.bank_id,
           b.bank_name,
           r.requested_quantity,
           r.request_date,
           r.status,
           COALESCE(x.distributed_quantity, 0)
               AS distributed_quantity,
           GREATEST(
               r.requested_quantity -
               COALESCE(x.distributed_quantity, 0), 0
           ) AS remaining_quantity
    FROM food_requests r
    JOIN users u ON u.user_id = r.beneficiary_id
    JOIN food_banks b ON b.bank_id = r.bank_id
    LEFT JOIN (
        SELECT request_id,
               SUM(distributed_quantity) AS distributed_quantity
        FROM distributions
        GROUP BY request_id
    ) x ON x.request_id = r.request_id
"""


def request_records(cur):
    sql = REQUEST_SQL
    params = ()

    if not is_staff():
        sql += " WHERE r.beneficiary_id = %s"
        params = (session["user_id"],)

    sql += " ORDER BY r.request_id DESC"

    return fetch_records(cur, sql, params)


def get_food_request(cur, request_id, lock=False):
    sql = """
        SELECT *
        FROM food_requests
        WHERE request_id = %s
    """

    if lock:
        sql += " FOR UPDATE"

    cur.execute(sql, (request_id,))
    record = cur.fetchone()

    if not record:
        abort(404)

    if not is_staff():
        if record["beneficiary_id"] != session["user_id"]:
            abort(403)

    return record


def validate_food_request(cur):
    bank_id = request.form.get("bank_id", type=int)
    quantity = positive_quantity("requested_quantity")

    if is_staff():
        beneficiary_id = request.form.get(
            "beneficiary_id", type=int
        )
    else:
        beneficiary_id = session["user_id"]

    cur.execute("""
        SELECT u.user_id
        FROM users u
        JOIN roles r ON r.role_id = u.role_id
        WHERE u.user_id = %s
        AND r.role_name = 'Beneficiary'
    """, (beneficiary_id,))

    if not cur.fetchone():
        raise ValueError("Select a valid beneficiary.")

    cur.execute("""
        SELECT bank_id FROM food_banks
        WHERE bank_id = %s
    """, (bank_id,))

    if not cur.fetchone():
        raise ValueError("Select a valid food bank.")

    return beneficiary_id, bank_id, quantity


def render_requests_page(cur, edit_record=None):
    return render_template(
        "requests.html",
        requests=request_records(cur),
        banks=bank_choices(cur),
        beneficiaries=(
            role_users(cur, "Beneficiary")
            if is_staff() else []
        ),
        edit_request=edit_record
    )


@app.route("/requests")
@roles_required("Admin", "Employee", "Beneficiary")
def requests():
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            return render_requests_page(cur)


@app.route("/requests/add", methods=["POST"])
@roles_required("Admin", "Employee", "Beneficiary")
def add_request():
    try:
        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                values = validate_food_request(cur)

                cur.execute("""
                    INSERT INTO food_requests (
                        beneficiary_id,
                        bank_id,
                        requested_quantity,
                        status
                    )
                    VALUES (%s, %s, %s, 'Pending')
                """, values)

        flash("Food request submitted successfully!", "success")

    except ValueError as error:
        flash(str(error), "error")

    except (
        ForeignKeyViolation,
        CheckViolation,
        NumericValueOutOfRange
    ):
        flash("Invalid food request information.", "error")

    return redirect(url_for("requests"))


@app.route(
    "/requests/edit/<int:request_id>",
    methods=["GET", "POST"]
)
@roles_required("Admin", "Employee", "Beneficiary")
def edit_request(request_id):
    try:
        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                record = get_food_request(
                    cur,
                    request_id,
                    lock=request.method == "POST"
                )

                if record["status"] != "Pending":
                    raise ValueError(
                        "Only pending requests can be edited."
                    )

                if request.method == "GET":
                    return render_requests_page(cur, record)

                values = validate_food_request(cur)

                cur.execute("""
                    UPDATE food_requests
                    SET beneficiary_id = %s,
                        bank_id = %s,
                        requested_quantity = %s
                    WHERE request_id = %s
                    AND status = 'Pending'
                """, (*values, request_id))

        flash("Food request updated successfully!", "success")

    except ValueError as error:
        flash(str(error), "error")

    except (
        ForeignKeyViolation,
        CheckViolation,
        NumericValueOutOfRange
    ):
        flash("Unable to update this request.", "error")

    return redirect(url_for("requests"))


@app.route(
    "/requests/delete/<int:request_id>",
    methods=["POST"]
)
@roles_required("Admin", "Employee", "Beneficiary")
def delete_request(request_id):
    try:
        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                record = get_food_request(
                    cur, request_id, lock=True
                )

                if record["status"] != "Pending":
                    raise ValueError(
                        "Only pending requests can be deleted."
                    )

                cur.execute("""
                    DELETE FROM food_requests
                    WHERE request_id = %s
                    AND status = 'Pending'
                """, (request_id,))

        flash("Food request deleted successfully!", "success")

    except ValueError as error:
        flash(str(error), "error")

    except ForeignKeyViolation:
        flash("This request has related records.", "error")

    return redirect(url_for("requests"))


@app.route(
    "/requests/status/<int:request_id>",
    methods=["POST"]
)
@roles_required("Admin", "Employee")
def update_request_status(request_id):
    status = request.form.get("status", "")

    try:
        if status not in ("Approved", "Rejected"):
            raise ValueError("Invalid request status.")

        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                record = get_food_request(
                    cur, request_id, lock=True
                )

                if record["status"] != "Pending":
                    raise ValueError(
                        "This request has already been reviewed."
                    )

                cur.execute("""
                    UPDATE food_requests
                    SET status = %s
                    WHERE request_id = %s
                    AND status = 'Pending'
                """, (status, request_id))

        flash("Food request " + status.lower() + "!", "success")

    except ValueError as error:
        flash(str(error), "error")

    except (CheckViolation, RaiseException):
        flash("Unable to change request status.", "error")

    return redirect(url_for("requests"))


# =========================================
# DISTRIBUTIONS
# =========================================

@app.route("/distributions")
@roles_required("Admin", "Employee")
def distributions():
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            approved_requests = fetch_records(
                cur,
                REQUEST_SQL + """
                    WHERE r.status = 'Approved'
                    AND r.requested_quantity >
                        COALESCE(x.distributed_quantity, 0)
                    ORDER BY r.request_date
                """
            )

            available_inventory = fetch_records(cur, """
                SELECT i.inventory_id,
                       d.bank_id,
                       d.food_name,
                       c.category_name,
                       i.available_quantity,
                       d.expiry_date
                FROM inventory i
                JOIN donations d
                    ON d.donation_id = i.donation_id
                JOIN food_categories c
                    ON c.category_id = d.category_id
                WHERE d.status = 'Accepted'
                AND i.available_quantity > 0
                AND d.expiry_date >= CURRENT_DATE
                ORDER BY d.expiry_date
            """)

            history = fetch_records(cur, """
                SELECT x.distribution_id,
                       x.request_id,
                       u.full_name AS beneficiary_name,
                       d.food_name,
                       b.bank_id,
                       b.bank_name,
                       x.distributed_quantity,
                       e.full_name AS employee_name,
                       x.distribution_date
                FROM distributions x
                JOIN food_requests r
                    ON r.request_id = x.request_id
                JOIN users u
                    ON u.user_id = r.beneficiary_id
                JOIN users e
                    ON e.user_id = x.employee_id
                JOIN inventory i
                    ON i.inventory_id = x.inventory_id
                JOIN donations d
                    ON d.donation_id = i.donation_id
                JOIN food_banks b
                    ON b.bank_id = d.bank_id
                ORDER BY x.distribution_id DESC
            """)

            banks = bank_choices(cur)

            beneficiaries_served = fetch_value(cur, """
                SELECT COUNT(DISTINCT r.beneficiary_id)
                FROM distributions x
                JOIN food_requests r
                    ON r.request_id = x.request_id
            """)

            today_distributions = fetch_value(cur, """
                SELECT COUNT(*)
                FROM distributions
                WHERE distribution_date = CURRENT_DATE
            """)

    total_available = sum(
        x["available_quantity"]
        for x in available_inventory
    )

    for item in available_inventory:
        item["expiry_date"] = item["expiry_date"].isoformat()
        item["available_quantity"] = float(
            item["available_quantity"]
        )

    return render_template(
        "distributions.html",
        approved_requests=approved_requests,
        available_inventory=available_inventory,
        distributions=history,
        banks=banks,
        selected_request_id=request.args.get(
            "request_id", type=int
        ),
        total_distributions=len(history),
        total_distributed=sum(
            x["distributed_quantity"] for x in history
        ),
        beneficiaries_served=beneficiaries_served,
        total_available=total_available,
        today_distributions=today_distributions
    )


@app.route("/distributions/add", methods=["POST"])
@roles_required("Admin", "Employee")
def add_distribution():
    try:
        request_id = request.form.get("request_id", type=int)
        inventory_id = request.form.get("inventory_id", type=int)
        quantity = positive_quantity("distributed_quantity")

        if not request_id or not inventory_id:
            raise ValueError(
                "Select a food request and inventory item."
            )

        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                food_request = get_food_request(
                    cur, request_id, lock=True
                )

                if food_request["status"] != "Approved":
                    raise ValueError(
                        "The food request must be approved."
                    )

                cur.execute("""
                    SELECT i.available_quantity,
                           d.bank_id,
                           d.status,
                           d.expiry_date,
                           CURRENT_DATE AS today
                    FROM inventory i
                    JOIN donations d
                        ON d.donation_id = i.donation_id
                    WHERE i.inventory_id = %s
                    FOR UPDATE OF i
                """, (inventory_id,))

                stock = cur.fetchone()

                if not stock:
                    raise ValueError("Inventory item not found.")

                if stock["bank_id"] != food_request["bank_id"]:
                    raise ValueError(
                        "Inventory must belong to the same food bank."
                    )

                if (
                    stock["status"] != "Accepted"
                    or stock["expiry_date"] < stock["today"]
                ):
                    raise ValueError(
                        "This food is not available for distribution."
                    )

                if quantity > stock["available_quantity"]:
                    raise ValueError("Insufficient inventory.")

                distributed = fetch_value(cur, """
                    SELECT COALESCE(
                        SUM(distributed_quantity), 0
                    )
                    FROM distributions
                    WHERE request_id = %s
                """, (request_id,))

                remaining = (
                    food_request["requested_quantity"]
                    - distributed
                )

                if quantity > remaining:
                    raise ValueError(
                        "Quantity exceeds the remaining request."
                    )

                cur.execute("""
                    INSERT INTO distributions (
                        request_id,
                        inventory_id,
                        employee_id,
                        distributed_quantity
                    )
                    VALUES (%s, %s, %s, %s)
                """, (
                    request_id,
                    inventory_id,
                    session["user_id"],
                    quantity
                ))

                updated_stock = fetch_value(cur, """
                    SELECT available_quantity
                    FROM inventory
                    WHERE inventory_id = %s
                """, (inventory_id,))

                if updated_stock != (
                    stock["available_quantity"] - quantity
                ):
                    raise ValueError(
                        "Inventory trigger failed. Distribution cancelled."
                    )

                updated_status = fetch_value(cur, """
                    SELECT status
                    FROM food_requests
                    WHERE request_id = %s
                """, (request_id,))

                if quantity == remaining:
                    if updated_status != "Completed":
                        raise ValueError(
                            "Request completion trigger failed."
                        )

        flash("Food distributed successfully!", "success")

    except ValueError as error:
        flash(str(error), "error")

    except (
        RaiseException,
        ForeignKeyViolation,
        CheckViolation,
        NumericValueOutOfRange
    ):
        flash(
            "Distribution failed. Check request and stock details.",
            "error"
        )

    return redirect(url_for("distributions"))


# =========================================
# USER MANAGEMENT
# =========================================

USER_SQL = """
    SELECT u.user_id,
           u.full_name,
           u.email,
           u.role_id,
           r.role_name,
           u.phone,
           u.address,
           u.created_at,
           (
               EXISTS (
                   SELECT 1 FROM donations d
                   WHERE d.donor_id = u.user_id
               )
               OR EXISTS (
                   SELECT 1 FROM food_requests f
                   WHERE f.beneficiary_id = u.user_id
               )
               OR EXISTS (
                   SELECT 1 FROM distributions x
                   WHERE x.employee_id = u.user_id
               )
           ) AS has_related_records
    FROM users u
    JOIN roles r ON r.role_id = u.role_id
"""


def render_users_page(cur, edit_record=None):
    records = fetch_records(
        cur, USER_SQL + " ORDER BY u.user_id"
    )

    roles = fetch_records(cur, """
        SELECT role_id, role_name
        FROM roles
        ORDER BY role_id
    """)

    new_users_count = fetch_value(cur, """
        SELECT COUNT(*)
        FROM users
        WHERE created_at >= DATE_TRUNC('month', CURRENT_DATE)
    """)

    return render_template(
        "users.html",
        users=records,
        roles=roles,
        edit_user=edit_record,
        new_users_count=new_users_count,
        admin_count=sum(
            x["role_name"] == "Admin" for x in records
        )
    )


def validate_user_details(cur, existing=None):
    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip().lower()
    phone = request.form.get("phone", "").strip()
    address = request.form.get("address", "").strip()
    role_id = request.form.get("role_id", type=int)
    password = request.form.get("password", "")
    confirmation = request.form.get("confirm_password", "")

    if not full_name or not email or not role_id:
        raise ValueError("Complete all required fields.")

    if (
        email.count("@") != 1
        or not email.split("@")[0]
        or "." not in email.split("@")[-1]
        or any(c.isspace() for c in email)
    ):
        raise ValueError("Enter a valid email address.")

    if password or confirmation or existing is None:
        if len(password) < 8:
            raise ValueError(
                "Password must contain at least eight characters."
            )

        if len(password.encode("utf-8")) > 72:
            raise ValueError("Password is too long.")

        if password != confirmation:
            raise ValueError("Passwords do not match.")

    cur.execute("""
        SELECT role_id FROM roles WHERE role_id = %s
    """, (role_id,))

    if not cur.fetchone():
        raise ValueError("Select a valid role.")

    sql = """
        SELECT user_id
        FROM users
        WHERE LOWER(email) = LOWER(%s)
    """

    params = [email]

    if existing:
        sql += " AND user_id != %s"
        params.append(existing["user_id"])

    cur.execute(sql, params)

    if cur.fetchone():
        raise ValueError("This email is already registered.")

    if existing and role_id != existing["role_id"]:
        if existing["user_id"] == session["user_id"]:
            raise ValueError("You cannot change your own role.")

        if existing["has_related_records"]:
            raise ValueError(
                "Cannot change the role of a user with related records."
            )

    return full_name, email, phone, address, role_id, password


@app.route("/users")
@roles_required("Admin")
def users():
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            return render_users_page(cur)


@app.route("/users/add", methods=["POST"])
@roles_required("Admin")
def add_user():
    try:
        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute("""
                    LOCK TABLE users IN SHARE ROW EXCLUSIVE MODE
                """)

                values = validate_user_details(cur)

                cur.execute("""
                    INSERT INTO users (
                        full_name,
                        email,
                        phone,
                        address,
                        role_id,
                        password_hash
                    )
                    VALUES (
                        %s, %s, %s, %s, %s,
                        crypt(%s, gen_salt('bf', 12))
                    )
                """, values)

        flash("User created successfully!", "success")

    except ValueError as error:
        flash(str(error), "error")

    except UniqueViolation:
        flash("This email is already registered.", "error")

    except (
        CheckViolation,
        ForeignKeyViolation,
        StringDataRightTruncation
    ):
        flash("Invalid user information.", "error")

    return redirect(url_for("users"))


@app.route(
    "/users/edit/<int:user_id>",
    methods=["GET", "POST"]
)
@roles_required("Admin")
def edit_user(user_id):
    try:
        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                if request.method == "POST":
                    cur.execute("""
                        LOCK TABLE users
                        IN SHARE ROW EXCLUSIVE MODE
                    """)

                cur.execute(
                    USER_SQL + " WHERE u.user_id = %s",
                    (user_id,)
                )

                existing = cur.fetchone()

                if not existing:
                    abort(404)

                if request.method == "GET":
                    return render_users_page(cur, existing)

                values = validate_user_details(cur, existing)

                full_name, email, phone, address, role_id, password = values

                if password:
                    cur.execute("""
                        UPDATE users
                        SET full_name = %s,
                            email = %s,
                            phone = %s,
                            address = %s,
                            role_id = %s,
                            password_hash =
                                crypt(%s, gen_salt('bf', 12))
                        WHERE user_id = %s
                    """, (*values, user_id))
                else:
                    cur.execute("""
                        UPDATE users
                        SET full_name = %s,
                            email = %s,
                            phone = %s,
                            address = %s,
                            role_id = %s
                        WHERE user_id = %s
                    """, (
                        full_name, email, phone,
                        address, role_id, user_id
                    ))

        flash("User updated successfully!", "success")

    except ValueError as error:
        flash(str(error), "error")

    except UniqueViolation:
        flash("This email is already registered.", "error")

    except (
        CheckViolation,
        ForeignKeyViolation,
        StringDataRightTruncation
    ):
        flash("Unable to update user information.", "error")

    return redirect(url_for("users"))


@app.route("/users/delete/<int:user_id>", methods=["POST"])
@roles_required("Admin")
def delete_user(user_id):
    try:
        if user_id == session["user_id"]:
            raise ValueError("You cannot delete your own account.")

        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute("""
                    LOCK TABLE users
                    IN SHARE ROW EXCLUSIVE MODE
                """)

                cur.execute(
                    USER_SQL + " WHERE u.user_id = %s",
                    (user_id,)
                )

                existing = cur.fetchone()

                if not existing:
                    abort(404)

                if existing["has_related_records"]:
                    raise ValueError(
                        "This user has related database records."
                    )

                cur.execute("""
                    DELETE FROM users WHERE user_id = %s
                """, (user_id,))

        flash("User deleted successfully!", "success")

    except ValueError as error:
        flash(str(error), "error")

    except ForeignKeyViolation:
        flash("This user has related database records.", "error")

    return redirect(url_for("users"))


# =========================================
# MANAGEMENT REPORTS
# =========================================

@app.route("/reports")
@roles_required("Admin", "Employee")
def reports():
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:

            # Query 1: Accepted donations

            accepted_donations = fetch_records(cur, """
                SELECT d.donation_id,
                       u.full_name AS donor_name,
                       d.food_name,
                       c.category_name,
                       b.bank_name,
                       d.quantity_kg,
                       d.donation_date,
                       d.expiry_date
                FROM donations d
                JOIN users u ON u.user_id = d.donor_id
                JOIN food_categories c
                    ON c.category_id = d.category_id
                JOIN food_banks b ON b.bank_id = d.bank_id
                WHERE d.status = 'Accepted'
                ORDER BY d.donation_date DESC
            """)

            # Query 2: Donations per food bank

            bank_reports = fetch_records(cur, """
                SELECT b.bank_name,
                       b.location,
                       b.capacity_kg,
                       COUNT(d.donation_id) AS donation_count,
                       COALESCE(SUM(d.quantity_kg), 0)
                           AS total_donated
                FROM food_banks b
                LEFT JOIN donations d
                    ON d.bank_id = b.bank_id
                    AND d.status = 'Accepted'
                GROUP BY b.bank_id,
                         b.bank_name,
                         b.location,
                         b.capacity_kg
                ORDER BY total_donated DESC
            """)

            # Query 3: Available inventory

            inventory_reports = fetch_records(cur, """
                SELECT i.inventory_id,
                       d.food_name,
                       c.category_name,
                       b.bank_name,
                       i.available_quantity,
                       d.expiry_date
                FROM inventory i
                JOIN donations d
                    ON d.donation_id = i.donation_id
                JOIN food_categories c
                    ON c.category_id = d.category_id
                JOIN food_banks b
                    ON b.bank_id = d.bank_id
                WHERE d.status = 'Accepted'
                AND i.available_quantity > 0
                AND d.expiry_date >= CURRENT_DATE
                ORDER BY d.expiry_date
            """)

            # Query 4: Above-average donations

            above_average_donations = fetch_records(cur, """
                SELECT d.donation_id,
                       u.full_name AS donor_name,
                       d.food_name,
                       b.bank_name,
                       d.quantity_kg,
                       ROUND(
                           d.quantity_kg - (
                               SELECT AVG(quantity_kg)
                               FROM donations
                               WHERE status = 'Accepted'
                           ), 2
                       ) AS above_average_by
                FROM donations d
                JOIN users u ON u.user_id = d.donor_id
                JOIN food_banks b ON b.bank_id = d.bank_id
                WHERE d.status = 'Accepted'
                AND d.quantity_kg > (
                    SELECT AVG(quantity_kg)
                    FROM donations
                    WHERE status = 'Accepted'
                )
                ORDER BY d.quantity_kg DESC
            """)

            # Query 5: Request status summary

            request_reports = fetch_records(cur, """
                SELECT status,
                       COUNT(*) AS request_count,
                       SUM(requested_quantity) AS total_requested
                FROM food_requests
                GROUP BY status
                ORDER BY status
            """)

            # Query 6: Expiring food

            expiring_reports = fetch_records(cur, """
                SELECT d.food_name,
                       b.bank_name,
                       i.available_quantity,
                       d.expiry_date,
                       d.expiry_date - CURRENT_DATE
                           AS days_remaining
                FROM inventory i
                JOIN donations d
                    ON d.donation_id = i.donation_id
                JOIN food_banks b ON b.bank_id = d.bank_id
                WHERE d.status = 'Accepted'
                AND i.available_quantity > 0
                AND d.expiry_date BETWEEN
                    CURRENT_DATE AND CURRENT_DATE + 7
                ORDER BY d.expiry_date
            """)

            # Query 7: Beneficiary distribution summary

            beneficiary_reports = fetch_records(cur, """
                SELECT u.user_id AS beneficiary_id,
                       u.full_name AS beneficiary_name,
                       COUNT(x.distribution_id)
                           AS distribution_count,
                       SUM(x.distributed_quantity)
                           AS total_received
                FROM distributions x
                JOIN food_requests r
                    ON r.request_id = x.request_id
                JOIN users u
                    ON u.user_id = r.beneficiary_id
                GROUP BY u.user_id, u.full_name
                ORDER BY total_received DESC
            """)

            generated_date = fetch_value(
                cur, "SELECT CURRENT_DATE"
            )

    total_donated = sum(
        x["quantity_kg"] for x in accepted_donations
    )

    total_available = sum(
        x["available_quantity"] for x in inventory_reports
    )

    total_distributed = sum(
        x["total_received"] for x in beneficiary_reports
    )

    average_donation = (
        total_donated / len(accepted_donations)
        if accepted_donations else 0
    )

    return render_template(
        "reports.html",
        generated_date=generated_date,
        accepted_donations=accepted_donations,
        bank_reports=bank_reports,
        inventory_reports=inventory_reports,
        above_average_donations=above_average_donations,
        request_reports=request_reports,
        expiring_reports=expiring_reports,
        beneficiary_reports=beneficiary_reports,
        total_accepted_donations=len(accepted_donations),
        total_donated=total_donated,
        total_available=total_available,
        total_distributed=total_distributed,
        beneficiaries_served=len(beneficiary_reports),
        expiring_count=len(expiring_reports),
        average_donation=average_donation,
        bank_labels=[
            x["bank_name"] for x in bank_reports
        ],
        bank_values=[
            float(x["total_donated"]) for x in bank_reports
        ],
        request_labels=[
            x["status"] for x in request_reports
        ],
        request_values=[
            x["request_count"] for x in request_reports
        ],
        beneficiary_labels=[
            x["beneficiary_name"] for x in beneficiary_reports
        ],
        beneficiary_values=[
            float(x["total_received"])
            for x in beneficiary_reports
        ],
        inventory_labels=[
            "Accepted Donations",
            "Distributed Food",
            "Available Inventory"
        ],
        inventory_values=[
            float(total_donated),
            float(total_distributed),
            float(total_available)
        ]
    )


if __name__ == "__main__":

    app.run(debug=False)



