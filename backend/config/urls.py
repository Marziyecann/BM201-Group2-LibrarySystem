from django.contrib import admin
from django.urls import include, path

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
]
