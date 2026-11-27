from django.urls import path
from .auth_views import (
    LoginAPIView,
    LogoutAPIView,
    CreateAdminAPIView,
)

urlpatterns = [
    path("login/", LoginAPIView.as_view(), name="api-login"),
    path("logout/", LogoutAPIView.as_view(), name="api-logout"),
    path(
        "create-admin/",
        CreateAdminAPIView.as_view(),
        name="create-admin",
    ),
]