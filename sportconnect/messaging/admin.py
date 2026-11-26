from django.contrib import admin

from .models import (
    Conversation,
    ConversationParticipant,
    Message,
    MessageAttachment,
    MessageRequest,
)


class ConversationParticipantInline(admin.TabularInline):
    model = ConversationParticipant
    extra = 0


class MessageAttachmentInline(admin.TabularInline):
    model = MessageAttachment
    extra = 0


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ["public_id", "kind", "title", "created_by", "updated_at"]
    list_filter = ["kind"]
    search_fields = ["title", "public_id"]
    readonly_fields = ["public_id", "created_at", "updated_at"]
    inlines = [ConversationParticipantInline]


@admin.register(ConversationParticipant)
class ConversationParticipantAdmin(admin.ModelAdmin):
    list_display = ["user", "conversation", "role", "left_at"]
    list_filter = ["role"]
    search_fields = ["user__username"]


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ["public_id", "conversation", "sender", "created_at"]
    search_fields = ["sender__username", "body"]
    readonly_fields = ["public_id", "created_at", "updated_at"]
    inlines = [MessageAttachmentInline]


@admin.register(MessageAttachment)
class MessageAttachmentAdmin(admin.ModelAdmin):
    list_display = ["message", "media"]
    search_fields = ["message__sender__username"]


@admin.register(MessageRequest)
class MessageRequestAdmin(admin.ModelAdmin):
    list_display = ["sender", "recipient", "status", "created_at"]
    list_filter = ["status"]
    search_fields = ["sender__username", "recipient__username"]
