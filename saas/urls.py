from .review import calendar
from . import graphic
from django.urls import include, path
from . import remote, billing, public, views, console, refunds, market, showcase, reportfollow

urlpatterns = [
    path("app/<uuid:wid>/review/", calendar),
    path("app/<uuid:wid>/graphic/", graphic.download),
    path("demo/medscale/", reportfollow.report),
    path("demo/medscale/updates/", reportfollow.preference),
    path("demo/medscale/confirm/<uuid:nonce>/", reportfollow.confirm),
    path("demo/medscale/<slug:topic>/", reportfollow.report),
    path("demo/medscale/draft/<slug:lang>/<int:day>/", showcase.export),
    path("operations/", console.console),
    path("app/<uuid:workspace_id>/refund/", refunds.request_refund),
    path("operations/refunds/<uuid:refund_id>/", refunds.review),
    path("app/", views.home),
    path("app/<uuid:wid>/", views.workspace),
    path("app/<uuid:wid>/market/", market.explore),
    path("app/<uuid:wid>/delete/", views.destructive),
    path("app/delete/", views.destructive),
    path("api/workspaces/<uuid:wid>/tools/", views.api),
    path("language/<str:code>/", views.language),
    path("preferences/", views.preferences),
    path("inquiry/", views.inquiry),
    path("unsubscribe/<uuid:token>/", views.unsubscribe),
    path("accounts/", include("allauth.urls")),
    path("app/<uuid:workspace_id>/checkout/", billing.checkout),
    path("app/<uuid:workspace_id>/portal/", billing.portal),
    path("billing/paddle/pay", billing.paddle_page),
    path("billing/hooks/<str:provider>/", billing.webhook),
    path("", public.page),
    *remote.urlpatterns,
    *[path(slug + "/", public.page, {"slug": slug}) for slug in public.paths],
]
