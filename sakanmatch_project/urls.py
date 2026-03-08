from django.contrib import admin
from django.urls import path, include
from django.shortcuts import redirect
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('core.urls')),
    path('accounts/', include('accounts.urls')),
    path('profiles/', include('profiles.urls')),
    path('listings/', include('listings.urls')),
    path('requests/', include('join_requests.urls')),
    path('messages/', include('messaging.urls')),
    path('messaging/', lambda request: redirect('/messages/')),
]

# Serve media files in development environment only
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
