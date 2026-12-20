from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/kimlik/", include("kimlik.urls")),
    path("api/katalog/", include("katalog.urls")),
    path("api/uyelik/", include("uyelik.urls")),
    path("api/odunc/", include("odunc.urls")),
    path("api/rezervasyon/", include("rezervasyon.urls")),
    path("api/ceza/", include("ceza.urls")),
    path("api/oneri/", include("oneri.urls")),
    path("api/yonetim/", include("yonetim.urls")),
    path("api/rapor/", include("rapor.urls")),
    path("api/asistan/", include("asistan.urls")),
    path("api/bildirim/", include("bildirim.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="api-docs"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
