from rest_framework import exceptions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from . import services
from .models import Notification
from .serializers import NotificationSerializer


class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    """B-1 bildirimler. Personel dahil herkes yalnizca kendi bildirimlerini gorur;
    baskasinin bildirimine erisen 404 alir (11).
    ?is_read=true|false
    GET  okunmamis/      okunmamis bildirim sayisi (ust menudeki rozet icin)
    POST <id>/okundu/    tek bildirimi okundu yapar
    POST hepsini_oku/    tum bildirimleri okundu yapar"""

    serializer_class = NotificationSerializer

    def get_queryset(self):
        qs = Notification.objects.filter(user=self.request.user)
        if (is_read := self.request.query_params.get("is_read")) is not None:
            if is_read.lower() not in ("true", "false"):
                raise exceptions.ValidationError({"is_read": "true ya da false olmalı."})
            qs = qs.filter(is_read=is_read.lower() == "true")
        return qs

    @action(detail=False, methods=["get"])
    def okunmamis(self, request):
        return Response({"count": services.okunmamis_sayisi(request.user)})

    @action(detail=True, methods=["post"])
    def okundu(self, request, pk=None):
        return Response(NotificationSerializer(services.okundu_isaretle(self.get_object())).data)

    @action(detail=False, methods=["post"])
    def hepsini_oku(self, request):
        return Response({"updated": services.hepsini_okundu_isaretle(request.user)})
