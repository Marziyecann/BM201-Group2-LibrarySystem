from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("books", views.BookViewSet, basename="book")
router.register("authors", views.AuthorViewSet, basename="author")
router.register("publishers", views.PublisherViewSet, basename="publisher")
router.register("categories", views.CategoryViewSet, basename="category")
router.register("copies", views.CopyViewSet, basename="copy")

urlpatterns = router.urls
