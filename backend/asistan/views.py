from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from kimlik.permissions import IsAdmin

from . import services
from .serializers import AsistanMesajSerializer


class AsistanSorView(APIView):
    """POST /api/asistan/sor/  ML-5: niyet tanima, kitap eslestirme ve yonlendirme."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        ser = AsistanMesajSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        result = services.mesaj_yanitla(ser.validated_data["message"], request.user)
        return Response(result)


class KutuphaneKurallariView(APIView):
    """GET /api/asistan/kurallar/  Guncel is kurali ayarlarini okunur liste olarak doner."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"rules": services.kutuphane_kurallari()})


class ModelDurumuView(APIView):
    """GET /api/asistan/model-durumu/  ML-6: Yalnizca Admin."""

    permission_classes = [IsAdmin]

    def get(self, request):
        return Response(services.model_durumu())


class ModelYenidenEgitView(APIView):
    """POST /api/asistan/model-durumu/yeniden-egit/  ML-6: Oneri modellerini yeniden egitir (Admin)."""

    permission_classes = [IsAdmin]

    def post(self, request):
        return Response(services.oneri_modellerini_yeniden_egit(user=request.user))
