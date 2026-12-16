import os
import bcrypt
import pandas as pd

from dotenv import load_dotenv
from cryptography.fernet import Fernet, InvalidToken
from supabase import create_client, Client


# ==========================================================
# ENVIRONMENT CONFIGURATION
# ==========================================================

load_dotenv()

URL = os.getenv("SUPABASE_URL")
KEY = os.getenv("SUPABASE_KEY")
FERNET_KEY = os.getenv("FERNET_KEY")

if not URL or not KEY:
    raise ValueError("Supabase credentials missing in .env")

if not FERNET_KEY:
    raise ValueError("FERNET_KEY missing in .env")


# ==========================================================
# SUPABASE CONNECTION
# ==========================================================

supabase: Client = create_client(URL, KEY)

ACCOUNT_SCHEMA = "Password_Manager"
ACCOUNT_TABLE = "account_details"
VAULT_SCHEMA = "User_details"
VAULT_TABLE = "user_details"


def _accounts():
    return supabase.schema(ACCOUNT_SCHEMA).table(ACCOUNT_TABLE)


def _vault():
    return supabase.schema(VAULT_SCHEMA).table(VAULT_TABLE)


# ==========================================================
# PASSWORD OPERATIONS
# ==========================================================

class PasswordOperations:

    def __init__(self):
        self._cipher = Fernet(FERNET_KEY.encode())

    # bcrypt hashing (one-way) - for the account login password
    def _encrypt_password(self, password):
        salt = bcrypt.gensalt()
        hashed_pass = bcrypt.hashpw(password.encode("utf-8"), salt)
        return hashed_pass.decode("utf-8")

    # bcrypt verification
    def _decrypt_password(self, password, hashed_pass):
        try:
            return bcrypt.checkpw(
                password.encode("utf-8"),
                hashed_pass.encode("utf-8")
            )
        except ValueError:  # malformed hash
            return False

    # Fernet encryption (two-way) - for saved app credentials
    def _encrypt_details(self, appname, username, password):
        return [
            self._cipher.encrypt(appname.encode()).decode(),
            self._cipher.encrypt(username.encode()).decode(),
            self._cipher.encrypt(password.encode()).decode(),
        ]

    # Fernet decryption
    def _decrypt_details(self, appname, username, password):
        return [
            self._cipher.decrypt(appname.encode()).decode(),
            self._cipher.decrypt(username.encode()).decode(),
            self._cipher.decrypt(password.encode()).decode(),
        ]


# ==========================================================
# ACCOUNT DETAILS
# ==========================================================

class account_details:

    def __init__(self, user_id=None):

        self._Existing_User = False
        self._user_id = user_id

        if user_id is not None:
            # limit(1) is safer than maybe_single(), which can return None
            response = (
                _accounts()
                .select("User_id")
                .eq("User_id", user_id)
                .limit(1)
                .execute()
            )
            self._Existing_User = bool(response.data)

    # ------------------------------------------------------
    # VERIFY USER
    # ------------------------------------------------------
    def verify_user(self , email_id):
        response = (_accounts()
                        .select("User_id")
                        .eq("Email", email_id)
                        .limit(1)
                        .execute()
                    )
        return bool(response.data)
    # ------------------------------------------------------
    # DISPLAY USER
    # ------------------------------------------------------
    def display_user(self, user_id):
        response = (_accounts()
                    .select("*")
                    .eq("User_id", user_id)
                    .limit(1)
                    .execute()
                            )
        return pd.DataFrame(response.data)
    # ------------------------------------------------------
    # REGISTER USER
    # ------------------------------------------------------
    def Register_user(self, data):

        if self._Existing_User:
            return "User already exists!!"

        existing_email = (
            _accounts()
            .select("User_id")
            .eq("Email", data["email"])
            .execute()
        )

        if existing_email.data:
            return "Email already registered!"

        account_password = data.get("password") or data.get("password_hash")

        if not account_password:
            return "Password is required"

        hashed_password = PasswordOperations()._encrypt_password(account_password)

        insert_data = {
            "Name": data["name"],
            "Email": data["email"],
            "Phone_Number": data["phone"],
            "age": data["age"],
            "Gender": data["gender"],
            "passkey": hashed_password
        }

        try:
            response = _accounts().insert(insert_data).execute()
        except Exception as e:
            return f"Registration failed: {e}"

        if not response.data:
            return "Registration failed!"

        self._user_id = response.data[0]["User_id"]
        self._Existing_User = True

        return {
            "message": "Registration successful",
            "User_id": self._user_id
        }

    # ------------------------------------------------------
    # RESET LOGIN PASSWORD (after OTP verification in Flask)
    # ------------------------------------------------------
    @staticmethod
    def reset_password(email, new_password):
        response = (
            _accounts()
            .select("User_id")
            .eq("Email", email)
            .limit(1)
            .execute()
        )
        if not response.data:
            return False

        user_id = response.data[0]["User_id"]
        hashed = PasswordOperations()._encrypt_password(new_password)
        updated = (
            _accounts()
            .update({"passkey": hashed})
            .eq("User_id", user_id)
            .execute()
        )
        return bool(updated.data)

    # ------------------------------------------------------
    # DELETE ACCOUNT
    # ------------------------------------------------------

    def delete_account(self):

        if not self._Existing_User:
            return "User doesn't exist"

        # remove the user's saved passwords first so nothing is left orphaned
        _vault().delete().eq("User_id", self._user_id).execute()

        response = _accounts().delete().eq("User_id", self._user_id).execute()

        self._Existing_User = False

        return response.data

    # ------------------------------------------------------
    # UPDATE ACCOUNT DETAILS
    # ------------------------------------------------------

    def update_details(self, data):

        if not self._Existing_User:
            return "User doesn't exist"

        response = (
            _accounts()
            .select("passkey")
            .eq("User_id", self._user_id)
            .limit(1)
            .execute()
        )

        if not response.data:
            return "User doesn't exist"

        password_object = PasswordOperations()

        if not password_object._decrypt_password(
            data["current_password"],
            response.data[0]["passkey"]
        ):
            return "Passwords didn't match"

        # the new email must not belong to someone else
        other = (
            _accounts()
            .select("User_id")
            .eq("Email", data["email"])
            .neq("User_id", self._user_id)
            .execute()
        )
        if other.data:
            return "Email already registered!"

        update_data = {
            "Name": data["name"],
            "Email": data["email"],
            "Phone_Number": data["phone"],
            "age": data["age"],
            "Gender": data["gender"]
        }

        # accept either key spelling; "default" / empty means keep old password
        new_password = data.get("new_password", data.get("New_Password", "default"))

        if new_password and new_password != "default":
            update_data["passkey"] = password_object._encrypt_password(new_password)

        response = (
            _accounts()
            .update(update_data)
            .eq("User_id", self._user_id)
            .execute()
        )

        return response.data


# ==========================================================
# LOGIN
# ==========================================================

class Login:

    @staticmethod
    def authenticate(email, password):

        response = (
            _accounts()
            .select("passkey,User_id")
            .eq("Email", email)
            .limit(1)
            .execute()
        )

        # data is an empty list [] when nothing matches (never None)
        if not response.data:
            return "Invalid Email"

        row = response.data[0]

        if PasswordOperations()._decrypt_password(password, row["passkey"]):
            return row["User_id"]

        return "Invalid Password"


# ==========================================================
# USER DETAILS / PASSWORD VAULT
# ==========================================================

class User_details:

    def __init__(self, user_id):
        self.user_id = user_id

    def display_records(self):

        response = (
            _vault()
            .select("*")
            .eq("User_id", self.user_id)
            .order("pass_id")
            .execute()
        )

        if not response.data:
            return "Save Your Passwords Here!! They are safe..."

        password_object = PasswordOperations()
        decrypted_records = []

        for record in response.data:
            try:
                decrypted = password_object._decrypt_details(
                    record["App_name"],
                    record["UserName"],
                    record["Password"]
                )
            except InvalidToken:
                return "error 901"  # wrong/changed FERNET_KEY

            decrypted_records.append({
                "pass_id": record["pass_id"],
                "Appname": decrypted[0],
                "Username": decrypted[1],
                "Password": decrypted[2]
            })

        return pd.DataFrame(decrypted_records)

    def insert_record(self, data):

        encrypted = PasswordOperations()._encrypt_details(
            data["appname"], data["username"], data["password"]
        )

        insert_data = {
            "User_id": self.user_id,
            "App_name": encrypted[0],
            "UserName": encrypted[1],
            "Password": encrypted[2]
        }

        return _vault().insert(insert_data).execute().data

    def update_record(self, data):

        encrypted = PasswordOperations()._encrypt_details(
            data["appname"], data["username"], data["password"]
        )

        update_data = {
            "App_name": encrypted[0],
            "UserName": encrypted[1],
            "Password": encrypted[2]
        }

        return (
            _vault()
            .update(update_data)
            .eq("pass_id", data["pass_id"])
            .eq("User_id", self.user_id)
            .execute()
            .data
        )

    def delete_record(self, pass_id):

        return (
            _vault()
            .delete()
            .eq("pass_id", pass_id)
            .eq("User_id", self.user_id)
            .execute()
            .data
        )

    def delete_all_records(self):

        return (
            _vault()
            .delete()
            .eq("User_id", self.user_id)
            .execute()
            .data
        )