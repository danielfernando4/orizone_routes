from django.contrib.auth import get_user_model, login
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView as AuthLoginView
from django.contrib.auth.views import LogoutView as AuthLogoutView
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, TemplateView

from .forms import UserRegistrationForm

User = get_user_model()


class RegisterView(CreateView):
    model = User
    form_class = UserRegistrationForm
    template_name = "users/register.html"

    def form_valid(self, form):
        response = super().form_valid(form)
        login(self.request, self.object)
        return response

    def get_success_url(self):
        return reverse("home")


class LoginView(AuthLoginView):
    template_name = "users/login.html"
    redirect_authenticated_user = True

    def get_success_url(self):
        return reverse("home")


class LogoutView(AuthLogoutView):
    next_page = reverse_lazy("users:login")


class ProfileView(LoginRequiredMixin, TemplateView):
    template_name = "users/profile.html"
