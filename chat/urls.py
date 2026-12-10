from django.urls import path

from . import views

# `app_name` gives these URLs a namespace, so templates write {% url 'chat:send' %}
# and there is no clash with a 'send' URL in another app.
app_name = 'chat'

urlpatterns = [
    # Full pages
    path('', views.home, name='home'),
    path('c/<uuid:session_uuid>/', views.session_detail, name='session'),

    # Endpoints called by htmx (they return HTML fragments, not full pages)
    path('chat/send/', views.send, name='send'),
    path('chat/stop/', views.stop, name='stop'),
    path('chat/commands/', views.command_suggestions, name='commands'),
    path('chat/attachments/', views.upload_attachments, name='upload'),
    path('chat/attachments/<int:attachment_id>/', views.attachment, name='attachment'),
    path('c/<uuid:session_uuid>/stream/', views.stream, name='stream'),
    path('c/<uuid:session_uuid>/title/', views.title, name='title'),
    # The sidebar's "⋯" menu
    path('c/<uuid:session_uuid>/pin/', views.pin, name='pin'),
    path('c/<uuid:session_uuid>/rename/', views.rename, name='rename'),
    path('c/<uuid:session_uuid>/delete/', views.delete, name='delete'),
    path('c/<uuid:session_uuid>/item/', views.chat_item, name='chat_item'),
]
