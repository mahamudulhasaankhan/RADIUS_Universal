"""
URL configuration for radius_manager project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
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
from django.contrib import admin
from django.urls import path, re_path
from django.views.generic import RedirectView
import radius_auth.views as views
import radius_auth.firewall_views as firewall_views

urlpatterns = [
    # Specific paths first so they take precedence over the admin catch-all.
    path('healthz', views.healthz, name='healthz'),
    path('healthz/', views.healthz, name='healthz-slash'),
    path('firewall-status/', firewall_views.firewall_status, name='firewall_status'),
    # Legacy /admin/ links redirect to root (admin is mounted at / now).
    re_path(r'^admin/(?P<path>.*)$', RedirectView.as_view(url='/%(path)s', permanent=False)),
    path('admin/', RedirectView.as_view(url='/', permanent=False)),
    # Login renders directly at / (no redirect, URL stays on /).
    path('', admin.site.login, name='home'),
    # Admin mounted at root: no /admin/ prefix anywhere.
    path('', admin.site.urls),
]