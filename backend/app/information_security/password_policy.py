"""
التحقق من قوة كلمة المرور.
الشروط: 8 حروف على الأقل، حرف كبير، حرف صغير، رقم، ورمز خاص.
"""
import re

# رسالة التعليمات التي تظهر للمستخدم
PASSWORD_RULES_TEXT = (
    "Password must be at least 8 characters and include uppercase, lowercase, "
    "a number, and a special character (e.g. !@#$%)."
)


def validate_password_strength(password: str) -> list[str]:
    """فحص شروط قوة الباسورد وإرجاع قائمة بالأخطاء (فارغة = الباسورد قوي)."""
    errors = []

    # الشرط 1: الطول لا يقل عن 8 حروف
    if len(password) < 8:
        errors.append("Must be at least 8 characters long.")

    # الشرط 2: وجود حرف كبير واحد على الأقل (A-Z)
    if not re.search(r"[A-Z]", password):
        errors.append("Must include at least one uppercase letter (A-Z).")

    # الشرط 3: وجود حرف صغير واحد على الأقل (a-z)
    if not re.search(r"[a-z]", password):
        errors.append("Must include at least one lowercase letter (a-z).")

    # الشرط 4: وجود رقم واحد على الأقل (0-9)
    if not re.search(r"[0-9]", password):
        errors.append("Must include at least one digit (0-9).")

    # الشرط 5: وجود رمز خاص واحد على الأقل
    if not re.search(r"[^A-Za-z0-9]", password):
        errors.append("Must include at least one special character (e.g. !@#$%).")

    return errors
