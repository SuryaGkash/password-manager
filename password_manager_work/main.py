import os
import time
import secrets
import hashlib
import hmac
import logging

import database_server as dbserver
from dotenv import load_dotenv
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_mail import Mail, Message

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"), override=True)

app = Flask(__name__, static_folder=os.path.join(BASE_DIR, "static"),
            template_folder=os.path.join(BASE_DIR, "templates"))
app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY")
if not app.config["SECRET_KEY"]:
    raise RuntimeError("FLASK_SECRET_KEY is missing from .env")
app.config.update(
    MAIL_SERVER="smtp.gmail.com", MAIL_PORT=587, MAIL_USE_TLS=True,
    MAIL_USE_SSL=False, MAIL_USERNAME=os.getenv("MAIL_USERNAME"),
    MAIL_PASSWORD=os.getenv("MAIL_PASSWORD"),
    MAIL_DEFAULT_SENDER=("Password Manager", os.getenv("MAIL_USERNAME")),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("VERCEL", "").lower() == "1",
)
if not app.config["MAIL_USERNAME"] or not app.config["MAIL_PASSWORD"]:
    logging.warning("Email settings are missing. OTP email routes will not work until configured.")
mail = Mail(app)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# In-memory OTP store is suitable for local development only.
registration_otps = {}
reset_otps = {}
OTP_EXPIRY = 300
MAX_ATTEMPTS = 5


def hash_otp(otp):
    return hashlib.sha256((otp + app.config["SECRET_KEY"]).encode()).hexdigest()


def send_email(otp, receiver, name, purpose="Email verification"):
    if not app.config["MAIL_USERNAME"] or not app.config["MAIL_PASSWORD"]:
        raise RuntimeError("Email settings are not configured")
    msg = Message(subject=f"Password Manager - {purpose}",
                  sender=("Password Manager", app.config["MAIL_USERNAME"]),
                  recipients=[receiver])
    msg.body = f"Hello {name},\n\nYour OTP is: {otp}\n\nIt expires in 5 minutes.\n\nPassword Manager"
    mail.send(msg)


def validate_password(password):
    if len(password) < 8:
        return False, "Password must contain at least 8 characters."
    if not any(c.isupper() for c in password):
        return False, "Password must contain a capital letter."
    if not any(not c.isalnum() for c in password):
        return False, "Password must contain a special character."
    if not any(c.isalpha() for c in password):
        return False, "Password must contain a letter."
    for a, b in zip(password, password[1:]):
        if a.isdigit() and b.isdigit() and abs(int(a) - int(b)) == 1:
            return False, "Password cannot contain consecutive numbers."
    return True, None


def current_user():
    return session.get("user_id")


def otp_record_valid(store, email):
    record = store.get(email)
    if not record:
        return None, (jsonify({"message": "No OTP request found. Please request a new OTP."}), 400)
    if time.time() > record["expiry"]:
        store.pop(email, None)
        return None, (jsonify({"message": "OTP expired. Request a new one."}), 400)
    if record["attempts"] >= MAX_ATTEMPTS:
        store.pop(email, None)
        return None, (jsonify({"message": "Too many incorrect attempts. Request a new OTP."}), 429)
    return record, None


@app.route("/")
def home():
    return render_template("interface/UI.html")


@app.route("/Signup")
def signup():
    return render_template("interface/signin.html")


@app.route("/Login")
def login():
    return render_template("interface/login.html")


@app.route("/forget")
def forget():
    return render_template("interface/forget.html")


@app.route("/logout", methods=["POST", "GET"])
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/send-OTP", methods=["POST"])
def send_otp():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    name = str(data.get("name", "")).strip()
    try:
        age = int(data.get("age"))
    except (ValueError, TypeError):
        return jsonify(message="Invalid age."), 400
    gender = str(data.get("gender", "")).strip()
    if not all([email, name, gender]) or not 18 <= age <= 150:
        return jsonify(message="Please provide valid name, email, age and gender."), 400
    if dbserver.account_details().verify_user(email):
        return jsonify(message="An account with this email already exists."), 409
    otp = f"{secrets.randbelow(9000) + 1000}"
    try:
        send_email(otp, email, name)
        registration_otps[email] = {"otp_hash": hash_otp(otp), "expiry": time.time()+OTP_EXPIRY,
                                   "attempts": 0, "verified": False}
        return jsonify(message="OTP sent successfully!"), 200
    except Exception:
        logger.exception("Registration OTP email failed")
        return jsonify(message="Unable to send OTP. Check email configuration."), 500


@app.route("/verify-OTP", methods=["POST"])
def verify_otp():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    otp = str(data.get("otp", "")).strip()
    if not email or not otp:
        return jsonify(message="Email and OTP are required."), 400
    record, error = otp_record_valid(registration_otps, email)
    if error:
        return error
    record["attempts"] += 1
    if not hmac.compare_digest(record["otp_hash"], hash_otp(otp)):
        return jsonify(message="Incorrect OTP."), 400
    record["verified"] = True
    return jsonify(message="Email verified successfully!"), 200


@app.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    gender = str(data.get("gender", "")).strip()
    phone = str(data.get("phone", "")).strip()
    password = str(data.get("password", ""))
    try:
        age = int(data.get("age"))
    except (ValueError, TypeError):
        return jsonify(message="Invalid age."), 400
    if not all([name, email, gender, phone, password]):
        return jsonify(message="All fields are required."), 400
    if not 18 <= age <= 150:
        return jsonify(message="Invalid age."), 400
    if not phone.isdigit() or len(phone) != 10:
        return jsonify(message="Invalid phone number."), 400
    otp = registration_otps.get(email)
    if not otp or not otp.get("verified") or time.time() > otp["expiry"]:
        return jsonify(message="Please verify your email first."), 403
    if dbserver.account_details().verify_user(email):
        return jsonify(message="An account with this email already exists."), 409
    valid, error = validate_password(password)
    if not valid:
        return jsonify(message=error), 400
    details = {"name": name, "age": age, "gender": gender,
               "email": email, "phone": phone, "password": password}
    try:
        result = dbserver.account_details().Register_user(details)
        if not isinstance(result, dict):
            logger.error("Registration rejected: %s", result)
            return jsonify(message="Registration failed. Please try again."), 500
        registration_otps.pop(email, None)
        return jsonify(message="Registration completed successfully!"), 201
    except Exception:
        logger.exception("Registration failed")
        return jsonify(message="Registration failed."), 500


@app.route("/login_request", methods=["POST"])
def login_request():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    if not email or not password:
        return jsonify(ok=False, message="Email and password are required."), 400
    try:
        result = dbserver.Login.authenticate(email, password)
        if result in ("Invalid Email", "Invalid Password"):
            return jsonify(ok=False, message="Invalid email or password."), 401
        session.clear()
        session["user_id"] = result
        session.permanent = True
        return jsonify(ok=True), 200
    except Exception:
        logger.exception("Login failed")
        return jsonify(ok=False, message="Unable to log in right now."), 500


@app.route("/dashboard")
def dashboard():
    user_id = current_user()
    if user_id is None:
        return redirect(url_for("login"))
    try:
        profile_rows = dbserver.account_details(user_id).display_user(user_id)
        profile = profile_rows.iloc[0].to_dict() if not profile_rows.empty else {}
        return render_template("interface/dashboard.html", profile=profile)
    except Exception:
        logger.exception("Dashboard load failed")
        return "Unable to load dashboard.", 500


@app.route("/api/records", methods=["GET", "POST"])
def records_api():
    user_id = current_user()
    if user_id is None:
        return jsonify(message="Please log in."), 401
    vault = dbserver.User_details(user_id)
    if request.method == "GET":
        try:
            records = vault.display_records()
            if isinstance(records, str):
                if records == "error 901":
                    return jsonify(message="Vault encryption key mismatch."), 500
                return jsonify(records=[])
            return jsonify(records=records.to_dict(orient="records"))
        except Exception:
            logger.exception("Could not fetch vault records")
            return jsonify(message="Could not load saved passwords."), 500
    data = request.get_json(silent=True) or {}
    appname = str(data.get("appname", "")).strip()
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    if not appname or not username or not password:
        return jsonify(message="App name, username and password are required."), 400
    try:
        inserted = vault.insert_record({"appname": appname, "username": username, "password": password})
        return jsonify(message="Password saved.", pass_id=inserted[0].get("pass_id") if inserted else None), 201
    except Exception:
        logger.exception("Could not save vault record")
        return jsonify(message="Could not save password."), 500


@app.route("/api/records/<int:pass_id>", methods=["PUT", "DELETE"])
def record_api(pass_id):
    user_id = current_user()
    if user_id is None:
        return jsonify(message="Please log in."), 401
    vault = dbserver.User_details(user_id)
    if request.method == "DELETE":
        try:
            deleted = vault.delete_record(pass_id)
            if not deleted:
                return jsonify(message="Record not found."), 404
            return jsonify(message="Password deleted."), 200
        except Exception:
            logger.exception("Could not delete vault record")
            return jsonify(message="Could not delete password."), 500
    data = request.get_json(silent=True) or {}
    appname = str(data.get("appname", "")).strip()
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    if not appname or not username or not password:
        return jsonify(message="App name, username and password are required."), 400
    try:
        updated = vault.update_record({"pass_id": pass_id, "appname": appname,
                                       "username": username, "password": password})
        if not updated:
            return jsonify(message="Record not found."), 404
        return jsonify(message="Password updated."), 200
    except Exception:
        logger.exception("Could not update vault record")
        return jsonify(message="Could not update password."), 500


@app.route("/api/forgot/send-otp", methods=["POST"])
def forgot_send_otp():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    if not email:
        return jsonify(message="Enter your email address."), 400
    # Same response whether the account exists or not, to reduce account enumeration.
    generic = "If an account exists for this email, an OTP has been sent."
    try:
        if dbserver.account_details().verify_user(email):
            otp = f"{secrets.randbelow(9000) + 1000}"
            send_email(otp, email, "there", "Password reset")
            reset_otps[email] = {"otp_hash": hash_otp(otp), "expiry": time.time()+OTP_EXPIRY,
                                 "attempts": 0, "verified": False}
        else:
            reset_otps.pop(email, None)
        return jsonify(message=generic), 200
    except Exception:
        logger.exception("Forgot-password OTP process failed")
        return jsonify(message="Unable to process the request right now."), 500


@app.route("/api/forgot/verify-otp", methods=["POST"])
def forgot_verify_otp():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    otp = str(data.get("otp", "")).strip()
    record, error = otp_record_valid(reset_otps, email)
    if error:
        return error
    record["attempts"] += 1
    if not hmac.compare_digest(record["otp_hash"], hash_otp(otp)):
        return jsonify(message="Incorrect OTP."), 400
    record["verified"] = True
    session["password_reset_email"] = email
    session["password_reset_verified_at"] = time.time()
    return jsonify(message="OTP verified. You can set a new password."), 200


@app.route("/api/forgot/reset", methods=["POST"])
def forgot_reset():
    email = session.get("password_reset_email")
    verified_at = session.get("password_reset_verified_at")
    if not email or not verified_at or time.time() - verified_at > OTP_EXPIRY:
        session.pop("password_reset_email", None)
        session.pop("password_reset_verified_at", None)
        return jsonify(message="Please verify a fresh OTP first."), 403
    record = reset_otps.get(email)
    if not record or not record.get("verified") or time.time() > record["expiry"]:
        return jsonify(message="OTP verification expired. Request a new OTP."), 403
    data = request.get_json(silent=True) or {}
    password = str(data.get("password", ""))
    valid, error = validate_password(password)
    if not valid:
        return jsonify(message=error), 400
    try:
        if not dbserver.account_details.reset_password(email, password):
            return jsonify(message="Could not reset password."), 400
        reset_otps.pop(email, None)
        session.pop("password_reset_email", None)
        session.pop("password_reset_verified_at", None)
        return jsonify(message="Password reset successfully. Please log in."), 200
    except Exception:
        logger.exception("Password reset failed")
        return jsonify(message="Could not reset password."), 500


@app.route("/api/account", methods=["DELETE"])
def delete_account_api():
    user_id = current_user()
    if user_id is None:
        return jsonify(message="Please log in."), 401
    try:
        result = dbserver.account_details(user_id).delete_account()
        session.clear()
        return jsonify(message="Account deleted."), 200
    except Exception:
        logger.exception("Account deletion failed")
        return jsonify(message="Could not delete account."), 500


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "false").lower() == "true")
