from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/katalog/", include("katalog.urls")),
    path("api/rezervasyon/", include("rezervasyon.urls")),
    path("api/ceza/", include("ceza.urls")),
    path("api/oneri/", include("oneri.urls")),
]
