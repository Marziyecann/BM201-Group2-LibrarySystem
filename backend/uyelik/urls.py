from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import MemberViewSet, MyProfileView

router = DefaultRouter()
router.register("members", MemberViewSet, basename="member")

urlpatterns = [path("me/", MyProfileView.as_view()), *router.urls]
