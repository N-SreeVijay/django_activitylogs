from django.urls import path
from .views import RegisterView, LoginView,LogoutView,TestProtectedView,MyActivityView,AllActivityView,VerifyOtpView,ResendOtpView,ConfirmLoginView

urlpatterns = [
    path('register/', RegisterView.as_view()),
    path("login/", LoginView.as_view()),
    path("confirm-login/", ConfirmLoginView.as_view()),
    path('logout/', LogoutView.as_view()),
    path('test/', TestProtectedView.as_view()),
    path("verify-otp/", VerifyOtpView.as_view(), name="verify-otp"),
    path('my-activity/', MyActivityView.as_view()),
    path('all-activity/', AllActivityView.as_view()),
    path("resend-otp/", ResendOtpView.as_view()),

    
    

]
