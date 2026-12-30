from django.urls import include, path
from . import remote, billing, public

urlpatterns = [
    path("accounts/", include("allauth.urls")),
    path("app/<uuid:workspace_id>/checkout/", billing.checkout),
    path("app/<uuid:workspace_id>/portal/", billing.portal),
    path("billing/hooks/<str:provider>/", billing.webhook),
    path("", public.page),
    *remote.urlpatterns,
    *[path(slug + "/", public.page, {"slug": slug}) for slug in public.paths],
]
