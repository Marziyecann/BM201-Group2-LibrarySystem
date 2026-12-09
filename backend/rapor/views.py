from rest_framework.response import Response
from rest_framework.views import APIView

from kimlik.permissions import IsAdmin

from . import services
from .exporters import exporter_olustur


class DashboardView(APIView):
    """RP-1: Temel gostergeler ve grafik verileri (yalnizca Admin)."""

    permission_classes = [IsAdmin]

    def get(self, request):
        return Response(services.dashboard_ozeti())


class PopulerView(APIView):
    """RP-2: En cok odunc alinan kitaplar ve kategoriler (yalnizca Admin)."""

    permission_classes = [IsAdmin]

    def get(self, request):
        return Response(services.populer_raporu(request.query_params))


class GecikenVeCezalarView(APIView):
    """RP-3: Geciken oduncler ve ceza raporu (yalnizca Admin)."""

    permission_classes = [IsAdmin]

    def get(self, request):
        return Response(services.geciken_ve_ceza_raporu(request.query_params))


class RaporExportView(APIView):
    """RP-4 (CSV) ve RP-5 (PDF) rapor disa aktarma (yalnizca Admin)."""

    permission_classes = [IsAdmin]

    def get(self, request, report_type, fmt):
        exporter = exporter_olustur(fmt)
        stem, title, subtitle, sections = services.rapor_tablolari(report_type, request.query_params)
        return exporter.to_response(stem, title, sections, subtitle=subtitle)
