
from django.contrib.auth import authenticate, login, logout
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

        # Django Login signal triggers Login notifications.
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

        # Django Logout signal triggers Logout notifications.
        logout(request)

        # Delete the user's API token.
        Token.objects.filter(user=user).delete()

        return Response(
            {"detail": "Logged out successfully."},
            status=status.HTTP_200_OK
        )
