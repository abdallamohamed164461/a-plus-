# Information Security Module (A Plus LMS)

This folder (`backend/app/information_security/`) contains all security controls implemented for the authentication system:

1. **`hashing.py` – Salted Password Hashing (`bcrypt`)**
   - Generates a unique random salt per user (`bcrypt.gensalt(rounds=12)`) before hashing.
   - Plaintext passwords are never stored in MySQL (`users.password_hash`).
   - During login, `verify_password()` compares the candidate password against the stored hash.

2. **`password_policy.py` – Strong Password Rules**
   - Enforces at least **8 characters**, **uppercase (`A-Z`)**, **lowercase (`a-z`)**, **digit (`0-9`)**, and **special symbol** (`validate_password_strength()`).

3. **`brute_force.py` – Brute-Force Protection**
   - Tracks `users.failed_login_attempts` and `users.locked_until`.
   - Allows a maximum of **3 failed login attempts**, then locks the account for **4 hours** (`LOCKOUT_HOURS = 4`, returning HTTP `429`).
   - Resets `failed_login_attempts` to `0` on successful login.

4. **`audit_logger.py` – Login Audit Logging**
   - Records every login attempt (success or failure, timestamp, identifier, user_id, IP, reason) in:
     - MySQL table `login_logs`
     - Text log file `backend/app/information_security/login_attempts.log`

## Other Security Files in the Project
- `backend/app/routers/auth.py` — `POST /auth/login` endpoint integrating all 4 controls above.
- `backend/app/deps/auth.py` — JWT signature verification (`HS256`) and Role-Based Access Control (`require_role`).
- `backend/app/core/security.py` — JWT creation & re-export of `hash_password` / `verify_password`.
- `index.html` & `js/login.js` — Login UI with password policy guidance and lockout error display.
