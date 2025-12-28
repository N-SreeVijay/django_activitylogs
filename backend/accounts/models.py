from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
from django.db import models
import uuid
from django.conf import settings
from django.utils import timezone
from django.utils.timezone import now 


class UserManager(BaseUserManager):
    def create_user(self, email, password=None):
        if not email:
            raise ValueError("Email is required")

        email = self.normalize_email(email)
        user = self.model(email=email)
        user.set_password(password)
        user.save()
        return user

    def create_superuser(self, email, password):
        user = self.create_user(email, password)
        user.is_staff = True
        user.is_superuser = True
        user.save()
        return user


class User(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_verified = models.BooleanField(default=False)


    created_at = models.DateTimeField(auto_now_add=True)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []

    active_token_jti = models.CharField(max_length=255, null=True, blank=True)


    objects = UserManager()

    def __str__(self):
        return self.email


class UserSession(models.Model):
    SESSION_END_CHOICES = (
        ("LOGOUT", "Logout"),
        ("FORCE_LOGOUT", "Force Logout"),
    )

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sessions"
    )

    is_active = models.BooleanField(default=True)




    login_time = models.DateTimeField(auto_now_add=True)
    logout_time = models.DateTimeField(null=True, blank=True)

    duration_minutes = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    ip_address = models.GenericIPAddressField()
    user_agent = models.TextField()

    ended_by = models.CharField(
        max_length=20,
        choices=SESSION_END_CHOICES,
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["user", "is_active"]),
        ]
    def calculate_duration(self):
        """
        Calculates session duration in minutes.
        Called on normal logout and force logout.
        """
        if self.login_time and self.logout_time:
            delta = self.logout_time - self.login_time
            self.duration_minutes = int(delta.total_seconds() // 60)


    def __str__(self):
        return f"{self.user.email} | {self.id} | {'Active' if self.is_active else 'Inactive'}"



class AuthConfig(models.Model):
    allow_multiple_sessions = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return "Auth Configuration"


class ActivityLog(models.Model):
    # ✅ Define constants
    REGISTER = "REGISTER"
    LOGIN = "LOGIN"
    LOGOUT = "LOGOUT"
    FORCE_LOGOUT = "FORCE_LOGOUT"

    ACTIVITY_CHOICES = (
        (REGISTER, "Register"),
        (LOGIN, "Login"),
        (LOGOUT, "Logout"),
        (FORCE_LOGOUT, "Force Logout"),
    )

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="activities"
    )

    session = models.ForeignKey(
        UserSession,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="activities"
    )

    activity_type = models.CharField(
        max_length=20,
        choices=ACTIVITY_CHOICES
    )

    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.email} - {self.activity_type}"


class OnlineUser(User):
    class Meta:
        proxy = True
        verbose_name = "Online User"
        verbose_name_plural = "Online Users"


class OfflineUser(User):
    class Meta:
        proxy = True
        verbose_name = "Offline User"
        verbose_name_plural = "Offline Users"


class EmailOTP(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="otps"
    )

    otp = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now_add=True)
    is_used = models.BooleanField(default=False)
    attempts = models.PositiveIntegerField(default=0)
    is_locked = models.BooleanField(default=False)

    def is_expired(self):
        return timezone.now() > self.created_at + timezone.timedelta(minutes=5)

    def __str__(self):
        return f"{self.user.email} - {self.otp}"
