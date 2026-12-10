from django.contrib import admin

from .models import ChatAttachment, ChatMessage, ChatSession


# Registering a model makes it editable at /admin/. list_display picks the columns,
# search_fields adds a search box, list_filter adds filters in the sidebar.
@admin.register(ChatSession)
class ChatSessionAdmin(admin.ModelAdmin):
    list_display = ('session_title', 'user', 'pinned', 'updated_at')
    search_fields = ('session_title', 'user__email')


@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ('id', 'chat_session', 'role', 'is_summarized_checkpoint', 'created_at')
    list_filter = ('role', 'is_summarized_checkpoint')

@admin.register(ChatAttachment)
class ChatAttachmentAdmin(admin.ModelAdmin):
    list_display = ('original_name', 'mime_type', 'chat_message', 'created_by', 'created_at')
    list_filter = ('mime_type',)
