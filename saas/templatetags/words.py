from django import template
from django.utils.translation import get_language

register = template.Library()


@register.simple_tag
def t(en, ar):
    return ar if get_language() == "ar" else en


@register.filter
def plan_limits(name):
    """Show the same limits used for monthly, non-trial plans."""
    from saas.services import LIMITS, METERS

    return dict(zip(METERS, LIMITS.get(name.lower(), ())))


@register.filter
def label(value):
    if value in ("api", "mcp"):
        return value.upper()
    if get_language() != "ar":
        return str(value).replace("_", " ").capitalize()
    return {
        "owner": "المالك", "administrator": "المشرف", "manager": "المدير",
        "analyst": "المحلل", "editor": "المحرر", "client": "العميل", "viewer": "المشاهد",
        "images": "الرسوم البيانية",
        "lookups": "البحث المباشر", "research": "الأبحاث", "reports": "التقارير", "exports": "التصدير",
        "trial": "تجريبي", "active": "نشط", "canceling": "قيد الإلغاء", "canceled": "ملغي",
        "expired": "منتهي", "past_due": "دفع متأخر", "unpaid": "غير مدفوع", "paid": "مدفوع",
        "failed": "فشل", "ok": "ناجح", "empty": "لا نتائج", "pending": "قيد الانتظار",
        "suppressed": "متوقف", "uncertain": "غير مؤكد", "sent": "تم الإرسال",
        "welcome": "ترحيب", "daily": "يومي", "weekly": "أسبوعي", "alert": "تنبيه",
        "payment": "الدفع", "subscription": "الاشتراك", "quota": "حد الاستخدام",
        "personal": "شخصي", "team": "فريق", "agency": "وكالة", "client": "عميل",
        "changed": "تغيّر", "unchanged": "دون تغيير", "gap": "فجوة", "stale": "قديم",
        "all": "الكل", "ads": "الإعلانات", "videos": "الفيديو", "hooks": "الافتتاحيات",
        "outliers": "الأداء الاستثنائي", "questions": "صوت العميل", "creators": "صنّاع المحتوى",
        "direct": "مباشر", "number": "رقم", "official": "رسمي", "partner": "شريك",
        "published": "منشور", "story": "مقال", "announcement": "إعلان جديد", "guide": "دليل",
        "Comparison": "مقارنة", "comparison": "مقارنة",
        "Walkthrough": "شرح عملي", "walkthrough": "شرح عملي",
        "question": "سؤال", "event": "فعالية", "retrospective": "حصيلة", "views": "مشاهدات",
        "likes": "إعجابات", "score": "نقاط", "active_ad": "إعلان نشط", "impressions_30d": "مرات الظهور خلال ٣٠ يوماً",
        "views_28d": "المشاهدات خلال ٢٨ يوماً", "news": "أخبار", "requested": "مطلوب",
        "submitting": "قيد الإرسال", "succeeded": "ناجح", "rejected": "مرفوض",
        "article": "مقالة", "video": "فيديو", "text": "نص", "image": "صورة",
        "ad": "إعلان", "carousel": "صور متتابعة", "post": "منشور",
    }.get(value, value)


@register.filter
def account_label(field):
    return {
        "email": t("Email address", "البريد الإلكتروني"),
        "login": t("Email address", "البريد الإلكتروني"),
        "password": t("Password", "كلمة المرور"),
        "password1": t("New password", "كلمة المرور الجديدة"),
        "password2": t("Confirm password", "تأكيد كلمة المرور"),
        "oldpassword": t("Current password", "كلمة المرور الحالية"),
        "remember": t("Remember me", "تذكّرني"),
        "code": t("Verification code", "رمز التحقق"),
    }.get(field.name, field.label)


@register.simple_tag
def account_input(field):
    return field.as_widget(attrs={"placeholder": "", "dir": "ltr"})
