from allauth.account.adapter import DefaultAccountAdapter
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from .models import Switch


def registration_open():
    return not Switch.objects.filter(name="pause_registration", enabled=True).exists()


class Registration(DefaultAccountAdapter):
    def is_open_for_signup(self, request):
        return registration_open() and super().is_open_for_signup(request)


class Social(DefaultSocialAccountAdapter):
    def is_open_for_signup(self, request, sociallogin):
        return registration_open() and super().is_open_for_signup(request, sociallogin)
