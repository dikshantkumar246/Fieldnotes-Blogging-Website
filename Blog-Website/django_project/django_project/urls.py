"""django_project URL Configuration

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
import os

from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.contrib.auth import views as auth_views
from django.http import HttpResponse
from django.urls import path, include, reverse
from users import views as user_views
#only for MEDIA_ROOT & MEDIA_URL...for placing in static folder...
from django.conf import settings
from django.conf.urls.static import static
from blog.sitemaps import PublishedPostSitemap


def robots_txt(request):
    sitemap_url = request.build_absolute_uri(reverse('sitemap'))
    return HttpResponse(
        f'User-agent: *\nAllow: /\nSitemap: {sitemap_url}\n',
        content_type='text/plain',
    )

urlpatterns = [  
    path('admin/', admin.site.urls),
    path('register/', user_views.register, name = 'register'), 
    path('profile/', user_views.profile, name = 'profile'),
    path('login/', user_views.login_choice, name = 'login'),
    path(
        'login/user/',
        auth_views.LoginView.as_view(template_name='users/login.html'),
        name='user-login',
    ),
    path('logout/', auth_views.LogoutView.as_view(template_name='users/logout.html'), name = 'logout'),
    path('password-reset', auth_views.PasswordResetView.as_view(template_name='users/password_reset.html'), name = 'password_reset'),
    path('password-reset-done', auth_views.PasswordResetDoneView.as_view(template_name='users/password_reset_done.html'), name = 'password_reset_done'),
    path('password-reset-confirm/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(template_name='users/password_reset_confirm.html'), name = 'password_reset_confirm'),
    path('password-reset-complete', auth_views.PasswordResetCompleteView.as_view(template_name='users/password_reset_complete.html'), name = 'password_reset_complete'),
    path('sitemap.xml', sitemap, {'sitemaps': {'posts': PublishedPostSitemap}}, name='sitemap'),
    path('robots.txt', robots_txt, name='robots-txt'),
    path('qa/', include('qa.urls')),
    path('', include('blog.urls'))
]

if settings.DEBUG or os.environ.get('RENDER_EXTERNAL_HOSTNAME'):
    urlpatterns += static(settings.MEDIA_URL, document_root = settings.MEDIA_ROOT)