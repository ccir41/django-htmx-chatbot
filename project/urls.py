"""Top-level URL configuration: the first place Django looks when a request arrives.

https://docs.djangoproject.com/en/6.1/topics/http/urls/
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

# Django tries these patterns from top to bottom and uses the first match.
# include() hands everything after the prefix over to an app's own urls.py.
urlpatterns = [
    path('admin/', admin.site.urls),
    path('user/', include('user.urls')),
    path('', include('chat.urls')),
]

# Serve uploaded files during development. (In production the web server does this.)
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
