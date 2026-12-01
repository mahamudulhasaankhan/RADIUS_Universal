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
    # Login page renders directly at / — no redirect, URL stays on the IP.
    path('', admin.site.login, name='home'),
    # Both forms work: probes usually call /healthz, Django default is /healthz/.
    path('healthz', views.healthz, name='healthz'),
    path('healthz/', views.healthz, name='healthz-slash'),
    path('admin/firewall-status/', firewall_views.firewall_status, name='firewall_status'),
    path('admin/', admin.site.urls),

    # Catch-all — any unmatched URL redirects to admin
    re_path(r'^.*$', RedirectView.as_view(url='/admin/', permanent=False)),
]