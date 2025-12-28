from django.contrib import admin
from .models import User, ActivityLog, UserSession, AuthConfig,OnlineUser,OfflineUser

class UserSessionInline(admin.TabularInline):
    model = UserSession
    extra = 0
    can_delete = False
    readonly_fields = (
        "id",
        "login_time",
        "logout_time",
        "duration_minutes",
        "is_active",
        "ended_by",
        "ip_address",
        "user_agent",
    )

    ordering = ("-login_time",)


class ActivityLogInline(admin.TabularInline):
    model = ActivityLog
    extra = 0
    can_delete = False
    readonly_fields = (
        "activity_type",
        "session",
        "ip_address",
        "user_agent",
        "created_at",
    )

    ordering = ("-created_at",)

@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "email",
        "online_status",
        "last_seen",
        "is_active",
        "is_staff",
        "last_login",
        "created_at",
    )

    readonly_fields = ("last_login", "created_at")
    ordering = ("-created_at",)

    inlines = [UserSessionInline, ActivityLogInline]

    # 🟢 ONLINE / OFFLINE
    def online_status(self, obj):
        return UserSession.objects.filter(
            user=obj,
            is_active=True
        ).exists()

    online_status.boolean = True
    online_status.short_description = "Online"

    # 🕒 LAST SEEN
    def last_seen(self, obj):
        session = (
            UserSession.objects.filter(user=obj)
            .order_by("-login_time")
            .first()
        )
        if not session:
            return None
        return session.logout_time or session.login_time

    last_seen.short_description = "Last Seen"



@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "activity_type",
        "session",
        "ip_address",
        "created_at",
    )

    ordering = ("-created_at",)
    list_filter = ("activity_type",)
    search_fields = ("user__email",)


@admin.register(UserSession)
class UserSessionAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "id",
        "is_active",
        "ended_by",
        "login_time",
        "logout_time",
        "duration_minutes",
    )

    list_filter = ("is_active", "ended_by")
    search_fields = ("user__email", "session_id")


@admin.register(AuthConfig)
class AuthConfigAdmin(admin.ModelAdmin):
    list_display = ("allow_multiple_sessions",)

@admin.register(OnlineUser)
class OnlineUserAdmin(admin.ModelAdmin):
    list_display = (
        "email",
        "last_seen",
        "is_active",
        "is_staff",
    )

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.filter(
            sessions__is_active=True
        ).distinct()

    def last_seen(self, obj):
        session = obj.sessions.filter(is_active=True).first()
        return session.login_time if session else None

    last_seen.short_description = "Online Since"


@admin.register(OfflineUser)
class OfflineUserAdmin(admin.ModelAdmin):
    list_display = (
        "email",
        "last_seen",
        "is_active",
        "is_staff",
    )

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.exclude(
            sessions__is_active=True
        ).distinct()

    def last_seen(self, obj):
        session = obj.sessions.order_by("-logout_time").first()
        return session.logout_time if session else None

    last_seen.short_description = "Last Seen"



