from django import template
from django.utils.translation import get_language

register = template.Library()


@register.simple_tag
def t(en, ar):
    return ar if get_language() == "ar" else en


@register.filter
def label(value):
    if get_language() != "ar":
        return str(value).replace("_", " ").capitalize()
    return {
        "owner": "المالك", "administrator": "المشرف", "manager": "المدير",
        "analyst": "المحلل", "editor": "المحرر", "client": "العميل", "viewer": "المشاهد",
        "lookups": "البحث المباشر", "research": "الأبحاث", "reports": "التقارير", "exports": "التصدير",
        "trial": "تجريبي", "active": "نشط", "canceling": "قيد الإلغاء", "canceled": "ملغي",
        "expired": "منتهي", "past_due": "دفع متأخر", "unpaid": "غير مدفوع", "paid": "مدفوع",
        "failed": "فشل", "ok": "ناجح", "empty": "لا نتائج", "pending": "قيد الانتظار",
        "suppressed": "متوقف", "uncertain": "غير مؤكد", "sent": "تم الإرسال",
        "welcome": "ترحيب", "daily": "يومي", "weekly": "أسبوعي", "alert": "تنبيه",
        "payment": "الدفع", "subscription": "الاشتراك", "quota": "حد الاستخدام",
        "personal": "شخصي", "team": "فريق", "agency": "وكالة", "client": "عميل",
    }.get(value, value)
