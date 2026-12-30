from django.utils import translation
from django.utils.cache import add_never_cache_headers


class Language:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        code = request.GET.get("lang", request.COOKIES.get("flow_language", "en"))
        request.LANGUAGE_CODE = "ar" if code == "ar" else "en"
        with translation.override(request.LANGUAGE_CODE):
            response = self.get_response(request)
        if request.GET.get("lang") in ("ar", "en"):
            response.set_cookie("flow_language", code, max_age=31536000,
                                secure=request.is_secure(), samesite="Lax")
        add_never_cache_headers(response)
        return response
