"""
URL configuration for pakelagi project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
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
from django.urls import include, path

from main.category_api import CategoryList

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/v1/categories/', CategoryList.as_view(), name='api-category-list'),
    path("accounts/", include("accounts.urls")),
    path("api/v1/accounts/", include("accounts.api_urls")),
    path("api/v1/auth/", include("accounts.token_urls")),
    path("api/v1/profiles/", include("profiles.api_urls")),
    path("profile/", include("profiles.urls")),
    path("listings/", include("listings.urls")),
    path("api/v1/listings/", include("listings.api_urls")),
    path("favorites/", include("favorites.urls")),
    path("api/v1/favorites/", include("favorites.api_urls")),
    path('guides/', include('sustainableguides.urls')),
    path('api/v1/guides/', include('sustainableguides.api_urls')),
    path('moderation/', include('moderations.urls')),
    path("api/v1/moderation/", include("moderations.api_urls")),
    path("", include("main.urls")),
    path('reports/', include('reports.urls')),
]

urlpatterns += [
    path("api/v1/reports/", include("reports.api_urls")),
]

# Fitur tambahan khusus mobile (docs/feat/listings/mobile-extras-api.md).
urlpatterns += [
    path("api/v1/cart/", include("orders.cart_urls")),
    path("api/v1/orders/", include("orders.api_urls")),
    path("api/v1/chats/", include("chats.api_urls")),
]
