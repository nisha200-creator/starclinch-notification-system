
import os
import secrets

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.authentication import TokenAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.response import Response
from rest_framework import status


class LoginAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        username = request.data.get("username", "").strip()
        password = request.data.get("password", "")

        if not username or not password:
            return Response(
                {"detail": "Username and password are required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is None:
            return Response(
                {"detail": "Invalid username or password."},
                status=status.HTTP_401_UNAUTHORIZED
            )

        # Triggers Django's Login notification signal.
        login(request, user)

        token, created = Token.objects.get_or_create(user=user)

        return Response({
            "token": token.key,
            "username": user.get_username(),
            "email": user.email,
        })


class LogoutAPIView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user

        # Triggers Django's Logout notification signal.
        logout(request)

        # Delete the user's API token.
        Token.objects.filter(user=user).delete()

        return Response(
            {"detail": "Logged out successfully."},
            status=status.HTTP_200_OK
        )


class CreateAdminAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        expected_secret = os.environ.get("BOOTSTRAP_SECRET", "")
        received_secret = request.headers.get(
            "X-Bootstrap-Secret", ""
        )

        if not expected_secret or not secrets.compare_digest(
            received_secret, expected_secret
        ):
            return Response(
                {"detail": "Unauthorized"},
                status=status.HTTP_401_UNAUTHORIZED
            )

        username = request.data.get("username", "").strip()
        email = request.data.get("email", "").strip()
        password = request.data.get("password", "")

        if not username or not password:
            return Response(
                {"detail": "Username and password are required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if User.objects.filter(username=username).exists():
            return Response(
                {"detail": "Username already exists."},
                status=status.HTTP_400_BAD_REQUEST
            )

        user = User.objects.create_superuser(
            username=username,
            email=email,
            password=password
        )

        return Response(
            {"detail": f"Superuser '{user.username}' created."},
            status=status.HTTP_201_CREATED
        )
