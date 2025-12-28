from rest_framework_simplejwt.authentication import JWTAuthentication
from django.http import JsonResponse
from rest_framework.exceptions import AuthenticationFailed
from .models import UserSession


class SessionAuthMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        self.jwt_auth = JWTAuthentication()

    def __call__(self, request):
        if request.path.startswith("/api/accounts/login/") \
           or request.path.startswith("/api/accounts/register/") \
           or request.path.startswith("/api/accounts/logout/"):
            return self.get_response(request)

        if request.path.startswith("/admin/"):
            return self.get_response(request)

        try:
            user_auth = self.jwt_auth.authenticate(request)
            if user_auth is None:
                return self.get_response(request)

            user, token = user_auth

            if not UserSession.objects.filter(user=user, is_active=True).exists():
                return JsonResponse(
                    {"detail": "User is logged out. Please login again."},
                    status=401
                )

        except AuthenticationFailed:
            return JsonResponse(
                {"detail": "Invalid or expired token."},
                status=401
            )

        return self.get_response(request)
