"""
التحقق من قوة كلمة المرور (باستخدام كود بايثون بسيط بدون regex أو مكتبات جاهزة).
الشروط:
1. الطول 8 حروف على الأقل.
2. حرف كبير واحد على الأقل (A-Z).
3. حرف صغير واحد على الأقل (a-z).
4. رقم واحد على الأقل (0-9).
5. رمز خاص واحد على الأقل (مثل !@#$%).
"""

# رسالة التعليمات التي تظهر للمستخدم
PASSWORD_RULES_TEXT = (
    "Password must be at least 8 characters and include uppercase, lowercase, "
    "a number, and a special character (e.g. !@#$%)."
)


def validate_password_strength(password: str) -> list[str]:
    """فحص شروط قوة الباسورد حرفاً بحرف وإرجاع قائمة بالأخطاء."""
    errors = []

    # الشرط 1: طول الباسورد لا يقل عن 8 حروف
    if len(password) < 8:
        errors.append("Must be at least 8 characters long.")

    # متغيرات لتتبع وجود كل نوع من الحروف
    has_upper = False
    has_lower = False
    has_digit = False
    has_symbol = False

    # المرور على كل حرف في كلمة المرور وفحصه يدوياً
    for ch in password:
        if "A" <= ch <= "Z":
            has_upper = True
        elif "a" <= ch <= "z":
            has_lower = True
        elif "0" <= ch <= "9":
            has_digit = True
        else:
            has_symbol = True

    if not has_upper:
        errors.append("Must include at least one uppercase letter (A-Z).")
    if not has_lower:
        errors.append("Must include at least one lowercase letter (a-z).")
    if not has_digit:
        errors.append("Must include at least one digit (0-9).")
    if not has_symbol:
        errors.append("Must include at least one special character (e.g. !@#$%).")

    return errors
