"""
الحماية من هجمات التخمين (Brute Force Protection).
القاعدة: 3 محاولات خاطئة كحد أقصى، ثم قفل الحساب لمدة 4 ساعات.
"""
from datetime import datetime, timedelta, timezone
from app.core.clock import now
from app.models.models import User

# الحد الأقصى للمحاولات الفاشلة قبل قفل الحساب
MAX_FAILED_ATTEMPTS = 3

# مدة قفل الحساب بالساعات
LOCKOUT_HOURS = 4


def _current_utc_time() -> datetime:
    """إرجاع الوقت الحالي بتوقيت UTC."""
    current = now()
    if current.tzinfo is not None:
        return current.astimezone(timezone.utc).replace(tzinfo=None)
    return current


def check_account_locked(user: User) -> datetime | None:
    """فحص هل الحساب مقفول حالياً أم لا."""
    if user.locked_until is None:
        return None

    # إذا كان وقت القفل ما زال في المستقبل -> الحساب مقفول
    if user.locked_until > _current_utc_time():
        return user.locked_until

    return None


def register_failed_attempt(user: User) -> tuple[int, datetime | None]:
    """تسجيل محاولة دخول خاطئة، وقفل الحساب عند الوصول إلى 3 محاولات."""
    current_time = _current_utc_time()

    # إذا انتهت مدة القفل السابقة، نبدأ العد من الصفر
    if user.locked_until is not None and user.locked_until <= current_time:
        user.failed_login_attempts = 0
        user.locked_until = None

    # زيادة عداد المحاولات الخاطئة بمقدار 1
    user.failed_login_attempts = (user.failed_login_attempts or 0) + 1

    # إذا وصلنا للحد الأقصى (3 محاولات) -> نقفل الحساب لمدة 4 ساعات
    if user.failed_login_attempts >= MAX_FAILED_ATTEMPTS:
        user.locked_until = current_time + timedelta(hours=LOCKOUT_HOURS)

    return user.failed_login_attempts, user.locked_until


def reset_failed_attempts(user: User) -> None:
    """تصفير العداد وإزالة القفل بعد نجاح تسجيل الدخول."""
    user.failed_login_attempts = 0
    user.locked_until = None
