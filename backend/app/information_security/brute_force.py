
# استيراد الأدوات الخاصة بالتاريخ والوقت
from datetime import datetime, timedelta, timezone

# استيراد دالة الوقت الحالية
from app.core.clock import now

# استيراد موديل المستخدم
from app.models.models import User


# أقصى عدد للمحاولات الخاطئة
MAX_ATTEMPTS = 3
MAX_FAILED_ATTEMPTS = MAX_ATTEMPTS

# مدة قفل الحساب بالساعات
LOCK_HOURS = 4
LOCKOUT_HOURS = LOCK_HOURS


# دالة تجيب الوقت الحالي بتوقيت UTC
def get_current_time():

    # نجيب الوقت الحالي
    current = now()

    # لو الوقت فيه Timezone نحوله إلى UTC
    if current.tzinfo is not None:
        current = current.astimezone(timezone.utc).replace(tzinfo=None)

    # نرجع الوقت بعد تحويله
    return current


# دالة تتأكد هل الحساب مقفول ولا لأ
def check_account_locked(user):

    # لو الحساب مفيهوش وقت قفل يبقى مش مقفول
    if user.locked_until is None:
        return None

    # لو وقت انتهاء القفل لسه في المستقبل يبقى الحساب مقفول
    if user.locked_until > get_current_time():
        return user.locked_until

    # لو وقت القفل انتهى يبقى الحساب مش مقفول
    return None


# دالة تسجل محاولة تسجيل دخول خاطئة
def register_failed_attempt(user):

    # نجيب الوقت الحالي
    current_time = get_current_time()

    # لو القفل القديم انتهى نبدأ عد المحاولات من الصفر
    if user.locked_until is not None and user.locked_until <= current_time:

        # نصفر عدد المحاولات الخاطئة
        user.failed_login_attempts = 0

        # نمسح وقت القفل القديم
        user.locked_until = None

    # نزود عدد المحاولات الخاطئة بمقدار واحد
    # لو العداد None نعتبره صفر
    user.failed_login_attempts = (user.failed_login_attempts or 0) + 1

    # نتأكد هل المستخدم وصل للحد الأقصى من المحاولات
    if user.failed_login_attempts >= MAX_ATTEMPTS:

        # نقفل الحساب لمدة 4 ساعات من الوقت الحالي
        user.locked_until = current_time + timedelta(hours=LOCK_HOURS)

    # نرجع عدد المحاولات ووقت انتهاء القفل
    return user.failed_login_attempts, user.locked_until


# دالة تصفر المحاولات بعد نجاح تسجيل الدخول
def reset_failed_attempts(user):

    # نصفر عدد المحاولات الخاطئة
    user.failed_login_attempts = 0

    # نشيل القفل من الحساب
    user.locked_until = None
