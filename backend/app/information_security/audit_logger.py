"""
تسجيل كل محاولات تسجيل الدخول (Audit Log).
يتم التسجيل في مكانين:
1. جدول login_logs في قاعدة بيانات MySQL.
2. ملف نصي login_attempts.log لسهولة المراجعة.
"""
from datetime import datetime, timezone
from pathlib import Path
import uuid
from sqlalchemy.orm import Session

from app.core.clock import now
from app.models.models import LoginLog

# مسار ملف الـ Log النصي داخل نفس المجلد
LOG_FILE_PATH = Path(__file__).resolve().with_name("login_attempts.log")


def _current_utc_time() -> datetime:
    """إرجاع الوقت الحالي بتوقيت UTC."""
    current = now()
    if current.tzinfo is not None:
        return current.astimezone(timezone.utc).replace(tzinfo=None)
    return current


def record_login_attempt(
    db: Session,
    *,
    identifier: str,
    user_id: str | None,
    ip_address: str,
    success: bool,
    reason: str,
) -> None:
    """حفظ تفاصيل محاولة الدخول (ناجحة أو فاشلة) في قاعدة البيانات وفي ملف الـ Log."""
    current_time = _current_utc_time()

    # 1. الحفظ في جدول login_logs في قاعدة البيانات
    log_row = LoginLog(
        id=f"log-{uuid.uuid4().hex[:12]}",
        identifier=identifier[:120],
        user_id=user_id,
        ip_address=ip_address[:45],
        success=success,
        reason=reason[:120],
        created_at=current_time,
    )
    db.add(log_row)

    # 2. الحفظ في الملف النصي login_attempts.log
    status_text = "SUCCESS" if success else "FAILED"
    log_line = (
        f"[{current_time.isoformat()}Z] {status_text} "
        f"identifier={identifier} user_id={user_id or '-'} "
        f"ip={ip_address} reason={reason}\n"
    )
    try:
        with LOG_FILE_PATH.open("a", encoding="utf-8") as log_file:
            log_file.write(log_line)
    except OSError:
        pass
