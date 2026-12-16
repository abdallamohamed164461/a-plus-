"""
تشفير كلمة المرور باستخدام (Salt + Hash) عبر مكتبة bcrypt.
الهدف: عدم تخزين كلمة المرور كنص صريح أبداً في قاعدة البيانات.
"""
import bcrypt


def hash_password(password: str) -> str:
    """توليد Salt عشوائي فريد ثم تشفير كلمة المرور قبل حفظها."""
    # 1. تحويل كلمة المرور من نص إلى Bytes
    password_bytes = password.encode("utf-8")

    # 2. توليد Salt عشوائي خاص بهذا المستخدم
    salt = bcrypt.gensalt(rounds=12)

    # 3. دمج الـ Salt مع الباسورد وعمل Hash
    hashed_bytes = bcrypt.hashpw(password_bytes, salt)

    # 4. إرجاع النتيجة كنص لتخزينها في قاعدة البيانات
    return hashed_bytes.decode("utf-8")


def verify_password(password: str, stored_hash: str) -> bool:
    """مقارنة كلمة المرور المدخلة مع الهاش المخزن عند تسجيل الدخول."""
    if not password or not stored_hash:
        return False

    try:
        # مقارنة الهاش بالهاش بأمان (bcrypt يستخرج الـ Salt تلقائياً من الهاش المخزن)
        return bcrypt.checkpw(password.encode("utf-8"), stored_hash.encode("utf-8"))
    except ValueError:
        return False
