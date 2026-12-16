# Password Manager (patched working copy)

## Included work
- Corrected registration/login integration to use bcrypt in `database_server.py` consistently.
- Registration now lets Supabase generate `User_id`; it no longer creates a UUID or double-hashes the password.
- Fixed account lookup and profile retrieval.
- Added authenticated vault JSON endpoints for listing, adding, editing and deleting records. Ownership is always taken from the Flask session, never from browser-supplied `User_id`.
- Added dashboard rendering, dynamic table, reveal/hide password, add/edit modal and delete actions.
- Fixed login form submission and navigation.
- Added forgot-password OTP, verification and password reset flow.
- Added logout and account deletion endpoints.

## Project structure
`main.py` and `database_server.py` are at the project root. HTML files are in `templates/interface/`; CSS and JS files are in `static/`.

## Setup
1. Create a virtual environment and install dependencies:
   ```bash
   python -m venv .venv
   # Windows: .venv\\Scripts\\activate
   # macOS/Linux: source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and fill in your Supabase URL, server-side key, Fernet key, Flask secret and Gmail SMTP app password.
3. Generate keys once:
   ```bash
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
   Use the first output for `FERNET_KEY`, second for `FLASK_SECRET_KEY`. Do not regenerate `FERNET_KEY` after storing encrypted vault records.
4. Confirm the Supabase schemas/tables and column names match the existing database architecture.
5. Start the app:
   ```bash
   python main.py
   ```
   Open `http://127.0.0.1:5000`.

## Important deployment notes
- OTP state is currently held in process memory. It is appropriate for a single-process local prototype, not multi-worker production. Move it to Redis or a database and add rate limiting before deployment.
- The Supabase secret/service key bypasses RLS. Keep it exclusively on the Flask server and enforce ownership checks on every query (the vault methods filter by both record ID and session user ID).
- Set `FLASK_DEBUG=false` outside local development and serve through HTTPS.
- Account deletion and password reset should be tested against a non-production/test account first.
- Email reset responses are intentionally generic to reduce account enumeration.

## Test status
The source files were syntax-checked during packaging. Live Supabase, SMTP, browser and end-to-end tests were not run because the local `.env` and database credentials are not part of this working copy.

## Publish on GitHub and deploy to Vercel

### 1. Prepare the repository

- Keep `.env` local. It is ignored by `.gitignore`.
- Commit `.env.example`, but never commit real Supabase keys, the Fernet key, Flask secret, or Gmail app password.
- Python version is pinned to 3.13 using `.python-version` for a reproducible Vercel build.

### 2. Push to GitHub (PowerShell)

Run these commands from this project directory. Create an empty GitHub repository first, then replace the URL below with its HTTPS or SSH URL.

```powershell
git init
git add .
git status
git commit -m "Initial Password Manager release"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/password-manager.git
git push -u origin main
```

Before `git commit`, inspect `git status` and make sure `.env`, `VirtualEnvironment/`, and `__pycache__/` are not listed.

### 3. Deploy from GitHub to Vercel

1. Sign in to Vercel and choose **Add New → Project**.
2. Import the GitHub repository you just pushed.
3. Keep the project root as `./` (the repository root).
4. Let Vercel detect the Flask app. No custom build command or output directory is required.
5. Under **Project → Settings → Environment Variables**, add the variables below for Production (and Preview if you want preview deployments):

   - `SUPABASE_URL`
   - `SUPABASE_KEY` (server-side secret key only)
   - `FERNET_KEY` (the exact existing key used to encrypt saved vault entries)
   - `FLASK_SECRET_KEY` (a long random secret; keep stable across deployments)
   - `MAIL_USERNAME`
   - `MAIL_PASSWORD` (Google App Password, not your normal Gmail password)

6. Deploy. After changing environment variables, redeploy so the new values are applied.

### 4. Test the live deployment

Test registration OTP, email verification, registration, login, dashboard, add/edit/delete vault records, forgot-password OTP, password reset, and logout. Use a test account first. Inspect Vercel **Deployments → Functions/Runtime Logs** if a request returns an error.

### Deployment limitations to address before real users

- OTP state (`registration_otps` and `reset_otps`) currently lives in Python process memory. Serverless instances can be restarted or scaled independently, so an OTP request and its verification may reach different instances. For reliable production use, move OTP records to a shared store such as Redis or Supabase with expiry and attempt limits.
- Add rate limiting to OTP and login endpoints before public launch.
- The Supabase secret/service key bypasses Row Level Security. Keep it server-side only and preserve the session-based ownership filters in every vault operation.
- Back up the Fernet key securely. If it changes, previously encrypted vault entries cannot be decrypted.
- This deployment setup makes the Flask app deployable; it does not replace live end-to-end testing of Supabase and SMTP credentials.
