from django.urls import path

from .views import AsistanSorView, KutuphaneKurallariView, ModelDurumuView, ModelYenidenEgitView

urlpatterns = [
    path("sor/", AsistanSorView.as_view(), name="asistan-sor"),
    path("kurallar/", KutuphaneKurallariView.as_view(), name="asistan-kurallar"),
    path("model-durumu/", ModelDurumuView.as_view(), name="model-durumu"),
    path("model-durumu/yeniden-egit/", ModelYenidenEgitView.as_view(), name="model-yeniden-egit"),
]
