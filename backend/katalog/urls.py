from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("books", views.BookViewSet, basename="book")
router.register("authors", views.AuthorViewSet)
router.register("publishers", views.PublisherViewSet)
router.register("categories", views.CategoryViewSet)
router.register("copies", views.CopyViewSet, basename="copy")

urlpatterns = router.urls
