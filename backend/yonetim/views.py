from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from kimlik.permissions import IsAdmin
from rapor.exporters import exporter_olustur

from . import services
from .models import AuditLog
from .serializers import AuditLogSerializer, SettingItemSerializer

User = get_user_model()


class SettingListView(APIView):
    """Y-1: Tum ayarlari listeler ve toplu gunceller (yalnizca Admin)."""

    permission_classes = [IsAdmin]

    def get(self, request):
        return Response(SettingItemSerializer(services.tum_ayarlar(), many=True).data)

    def patch(self, request):
        payload = request.data.get("settings") if isinstance(request.data, dict) and "settings" in request.data else request.data
        updated = services.ayar_guncelle(payload, user=request.user)
        return Response(SettingItemSerializer(updated, many=True).data)

    def put(self, request):
        return self.patch(request)


class SettingDetailView(APIView):
    """Y-1: Tek bir ayari okur veya gunceller (yalnizca Admin)."""

    permission_classes = [IsAdmin]

    def get(self, request, key):
        item = next((s for s in services.tum_ayarlar() if s["key"] == key), None)
        if item is None:
            return Response({"detail": "Ayar bulunamadı."}, status=status.HTTP_404_NOT_FOUND)
        return Response(SettingItemSerializer(item).data)

    def patch(self, request, key):
        if key not in services.SPEC_BY_KEY:
            return Response({"detail": "Ayar bulunamadı."}, status=status.HTTP_404_NOT_FOUND)
        if "value" not in request.data:
            return Response({"value": ["Bu alan zorunludur."]}, status=status.HTTP_400_BAD_REQUEST)
        updated = services.ayar_guncelle({key: request.data["value"]}, user=request.user)
        item = next(s for s in updated if s["key"] == key)
        return Response(SettingItemSerializer(item).data)

    def put(self, request, key):
        return self.patch(request, key)


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """Y-2 goruntuleme, Y-3 filtreleme (?action=, ?entity=, ?user=, ?date_from=, ?date_to=, ?search=)
    ve CSV/PDF disa aktarma. Yalnizca Admin."""

    serializer_class = AuditLogSerializer
    permission_classes = [IsAdmin]

    def get_queryset(self):
        qs = AuditLog.objects.select_related("user")
        return services.audit_filtrele(qs, self.request.query_params)

    @action(detail=False, methods=["get"], url_path="filters")
    def filter_options(self, request):
        actions = list(AuditLog.objects.order_by("action").values_list("action", flat=True).distinct())
        entities = list(AuditLog.objects.order_by("entity").values_list("entity", flat=True).distinct())
        user_ids = AuditLog.objects.exclude(user_id=None).values_list("user_id", flat=True).distinct()
        users = list(User.objects.filter(id__in=user_ids).order_by("username").values("id", "username"))
        return Response({"actions": actions, "entities": entities, "users": users})

    def _export(self, request, fmt: str):
        qs = self.get_queryset()[:5000]
        rows = [
            [
                timezone.localtime(log.timestamp).strftime("%d.%m.%Y %H:%M:%S"),
                log.user.username if log.user_id else "Sistem",
                log.action,
                log.entity,
                log.entity_id,
                log.detail,
            ]
            for log in qs
        ]
        exporter = exporter_olustur(fmt)
        return exporter.to_response(
            filename_stem="audit_log",
            title="Audit Log Kayıtları",
            subtitle=f"Oluşturulma: {timezone.localtime().strftime('%d.%m.%Y %H:%M')} · Toplam {len(rows)} kayıt",
            sections=[
                {
                    "title": "",
                    "headers": ["Tarih / Saat", "Kullanıcı", "İşlem", "Varlık", "Kayıt No", "Detay"],
                    "rows": rows,
                }
            ],
        )

    @action(detail=False, methods=["get"], url_path="export/csv")
    def export_csv(self, request):
        return self._export(request, "csv")

    @action(detail=False, methods=["get"], url_path="export/pdf")
    def export_pdf(self, request):
        return self._export(request, "pdf")
