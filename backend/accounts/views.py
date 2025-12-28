from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAdminUser
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.authentication import JWTAuthentication
from django.utils import timezone

from .serializers import RegisterSerializer, LoginSerializer,ActivityLogSerializer
from .models import ActivityLog,UserSession,AuthConfig

from .utils import generate_otp, send_otp_email
from .models import EmailOTP

from django.contrib.auth import get_user_model

from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

User = get_user_model()



class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=400)

        user = serializer.save(is_active=True, is_verified=False)

        otp = generate_otp()
        EmailOTP.objects.create(user=user, otp=otp)
        send_otp_email(user.email, otp)

        return Response({
            "message": "Registration successful. OTP sent to email."
        }, status=201)


class VerifyOtpView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get("email", "").strip()
        otp_input = str(request.data.get("otp", "")).strip()

        if not email or not otp_input:
            return Response(
                {"detail": "Email and OTP required"},
                status=400
            )

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return Response(
                {"detail": "Invalid user"},
                status=400
            )

        # Get latest OTP
        otp_obj = (
            EmailOTP.objects.filter(user=user)
            .order_by("-created_at")
            .first()
        )

        if not otp_obj:
            return Response({"detail": "OTP not found"}, status=400)

        # 🔒 Check if locked
        if otp_obj.is_locked:
            return Response(
                {"detail": "Account locked due to multiple invalid OTP attempts"},
                status=403
            )

        if otp_obj.is_used:
            return Response({"detail": "OTP already used"}, status=400)

        if otp_obj.is_expired():
            return Response({"detail": "OTP expired"}, status=400)

        # ❌ Wrong OTP
        if otp_obj.otp.strip() != otp_input:
            otp_obj.attempts += 1

            if otp_obj.attempts >= 3:
                otp_obj.is_locked = True
                otp_obj.save(update_fields=["attempts", "is_locked"])
                return Response(
                    {"detail": "Account locked due to multiple invalid OTP attempts"},
                    status=403
                )

            otp_obj.save(update_fields=["attempts"])
            return Response({"detail": "Incorrect OTP"}, status=400)

        # ✅ Correct OTP
        otp_obj.is_used = True
        otp_obj.save(update_fields=["is_used"])

        user.is_verified = True
        user.save(update_fields=["is_verified"])

        return Response(
            {"message": "Account verified successfully"},
            status=200
        )

class ResendOtpView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get("email", "").strip()

        if not email:
            return Response(
                {"detail": "Email required"},
                status=400
            )

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return Response(
                {"detail": "Invalid user"},
                status=400
            )

        # 🔒 Check lock
        last_otp = EmailOTP.objects.filter(user=user).order_by("-created_at").first()
        if last_otp and last_otp.is_locked:
            return Response(
                {"detail": "Account locked. Cannot resend OTP."},
                status=403
            )

        # ❌ Invalidate old OTPs
        EmailOTP.objects.filter(user=user, is_used=False).update(is_used=True)

        # 🔁 Generate new OTP
        otp = generate_otp()
        EmailOTP.objects.create(user=user, otp=otp)
        send_otp_email(user.email, otp)

        return Response(
            {"message": "New OTP sent to email"},
            status=200
        )


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        user = serializer.validated_data["user"]

        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])

        auth_config = AuthConfig.objects.first()
        allow_multiple = auth_config.allow_multiple_sessions if auth_config else False

        # 🔍 Check for active sessions
        active_sessions = UserSession.objects.filter(user=user, is_active=True)

        # 🚨 STEP 1: If active session exists → inform second browser
        if active_sessions.exists() and not allow_multiple:
            session = active_sessions.first()

            return Response(
                {
                    "session_exists": True,
                    "session": {
                        "id": str(session.id),
                        "ip_address": session.ip_address,
                        "user_agent": session.user_agent,
                        "login_time": session.login_time,
                    }
                },
                status=status.HTTP_409_CONFLICT
            )

        # ✅ No conflict → proceed with normal login
        new_session = UserSession.objects.create(
            user=user,
            ip_address=self.get_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
            is_active=True
        )

        ActivityLog.objects.create(
            user=user,
            session=new_session,
            activity_type=ActivityLog.LOGIN,
            ip_address=self.get_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", "")
        )

        refresh = RefreshToken.for_user(user)

        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "session_id": str(new_session.id)
            },
            status=status.HTTP_200_OK
        )

    def get_ip(self, request):
        xff = request.META.get("HTTP_X_FORWARDED_FOR")
        return xff.split(",")[0] if xff else request.META.get("REMOTE_ADDR")


class ConfirmLoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        session_id = request.data.get("session_id")

        if not session_id:
            return Response(
                {"detail": "session_id is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            old_session = UserSession.objects.get(
                id=session_id,
                is_active=True
            )
        except UserSession.DoesNotExist:
            return Response(
                {"detail": "Session not found or already inactive"},
                status=status.HTTP_400_BAD_REQUEST
            )

        user = old_session.user

        # 🔒 1. Force logout old session
        old_session.is_active = False
        old_session.logout_time = timezone.now()
        old_session.ended_by = "FORCE_LOGOUT"
        old_session.calculate_duration()
        old_session.save()

        ActivityLog.objects.create(
            user=user,
            session=old_session,
            activity_type=ActivityLog.FORCE_LOGOUT,
            ip_address=self.get_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", "")
        )

        # 🔴 2. Notify old browser via WebSocket
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            f"user_{user.id}",
            {
                "type": "force_logout",
            }
        )

        # ✅ 3. Create new session for second browser
        new_session = UserSession.objects.create(
            user=user,
            ip_address=self.get_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
            is_active=True
        )

        ActivityLog.objects.create(
            user=user,
            session=new_session,
            activity_type=ActivityLog.LOGIN,
            ip_address=self.get_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", "")
        )

        # 🔑 4. Generate tokens
        refresh = RefreshToken.for_user(user)

        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "session_id": str(new_session.id)
            },
            status=status.HTTP_200_OK
        )

    def get_ip(self, request):
        xff = request.META.get("HTTP_X_FORWARDED_FOR")
        return xff.split(",")[0] if xff else request.META.get("REMOTE_ADDR")


class LogoutView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get("refresh")

        if not refresh_token:
            return Response(
                {"detail": "Refresh token required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # 1️⃣ Blacklist refresh token
        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
        except Exception:
            return Response(
                {"detail": "Invalid refresh token"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # 2️⃣ Find active session
        session = UserSession.objects.filter(
            user=request.user,
            is_active=True
        ).first()

        if not session:
            return Response(
                {"detail": "No active session found"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # 3️⃣ Close session
        session.is_active = False
        session.logout_time = timezone.now()
        session.ended_by = "LOGOUT"
        session.save(update_fields=["is_active", "logout_time", "ended_by"])
        session.calculate_duration()
        session.save()

        # 4️⃣ Log activity
        ActivityLog.objects.create(
            user=request.user,
            session=session,
            activity_type=ActivityLog.LOGOUT,
            ip_address=self.get_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", "")
        )

        return Response(
            {"message": "Logged out successfully"},
            status=status.HTTP_200_OK
        )

    def get_ip(self, request):
        xff = request.META.get("HTTP_X_FORWARDED_FOR")
        return xff.split(",")[0] if xff else request.META.get("REMOTE_ADDR")


class TestProtectedView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({
            "message": "You are authenticated",
            "user": request.user.email
        })


class MyActivityView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        activities = ActivityLog.objects.filter(
            user=request.user
        ).order_by('-created_at')

        serializer = ActivityLogSerializer(activities, many=True)
        return Response(serializer.data)

      
class AllActivityView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        activities = ActivityLog.objects.all().order_by('-created_at')
        serializer = ActivityLogSerializer(activities, many=True)
        return Response(serializer.data)
