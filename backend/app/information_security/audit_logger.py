
from datetime import datetime, timezone
from pathlib import Path
import uuid
from sqlalchemy.orm import Session
from app.core.clock import now
from app.models.models import LoginLog


# تحديد مكان ملف تسجيل المحاولات
LOG_FILE_PATH = Path(__file__).resolve().with_name("login_attempts.log")


# دالة تجيب الوقت الحالي بتوقيت UTC
def get_current_time():

    # نجيب الوقت الحالي
    current = now()

    # لو الوقت فيه Timezone نحوله إلى UTC
    if current.tzinfo is not None:
        current = current.astimezone(timezone.utc).replace(tzinfo=None)

    # نرجع الوقت
    return current


# دالة تسجل محاولة تسجيل الدخول
def record_login_attempt(
    db,
    *,
    identifier,
    user_id,
    ip_address,
    success,
    reason
):

    # نجيب الوقت الحالي
    current_time = get_current_time()

    # نعمل ID عشوائي خاص بعملية التسجيل
    log_id = f"log-{uuid.uuid4().hex[:12]}"

    # نجهز البيانات اللي هتتخزن في قاعدة البيانات
    log_row = LoginLog(

        # ID الخاص بالعملية
        id=log_id,

        # اسم المستخدم أو البريد الإلكتروني (بحد أقصى 120 حرف)
        identifier=identifier[:120],

        # ID المستخدم
        user_id=user_id,

        # عنوان IP (بحد أقصى 45 حرف)
        ip_address=ip_address[:45],

        # هل تسجيل الدخول نجح؟
        success=success,

        # سبب نجاح أو فشل تسجيل الدخول
        reason=reason[:120],

        # وقت حدوث المحاولة
        created_at=current_time
    )

    # نضيف البيانات لقاعدة البيانات
    db.add(log_row)

    # نحدد حالة تسجيل الدخول
    if success:
        status_text = "SUCCESS"
    else:
        status_text = "FAILED"

    # نجهز السطر اللي هيتكتب في الملف النصي
    log_line = (
        f"[{current_time.isoformat()}Z] {status_text} "
        f"identifier={identifier} user_id={user_id or '-'} "
        f"ip={ip_address} reason={reason}\n"
    )

    # نحاول نفتح الملف ونضيف فيه البيانات
    try:

        # نفتح الملف بوضع الإضافة (a)
        # لو الملف مش موجود هيتعمل تلقائياً
        with LOG_FILE_PATH.open("a", encoding="utf-8") as log_file:

            # نكتب تفاصيل المحاولة في الملف
            log_file.write(log_line)

    # لو حصلت مشكلة أثناء التعامل مع الملف
    except OSError:

        # نتجاهل الخطأ ونكمل البرنامج
        pass
