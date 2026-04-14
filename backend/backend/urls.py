from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    ClassificationOptionViewSet,
    DocumentClassificationViewSet,
    DocumentViewSet,
    RequiredFieldConfigViewSet,
    SearchViewSet,
    UserViewSet,
)

router = DefaultRouter()
router.register("users", UserViewSet, basename="user")
router.register("documents", DocumentViewSet, basename="document")
router.register(
    "classification-options", ClassificationOptionViewSet, basename="classification-option"
)
router.register(
    "document-classifications",
    DocumentClassificationViewSet,
    basename="document-classification",
)
router.register(
    "required-field-configs", RequiredFieldConfigViewSet, basename="required-field-config"
)
router.register("search", SearchViewSet, basename="search")

urlpatterns = [
    path("", include(router.urls)),
]
