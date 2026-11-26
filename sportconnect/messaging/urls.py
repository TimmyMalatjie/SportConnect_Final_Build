from django.urls import path

from . import views

app_name = "messaging"

urlpatterns = [
    path("", views.conversation_list, name="conversation_list"),
    path("search/", views.message_search, name="message_search"),
    path("new/", views.conversation_create, name="conversation_create"),
    path("new/group/", views.group_conversation_create, name="group_conversation_create"),
    path("<uuid:public_id>/", views.conversation_detail, name="conversation_detail"),
    path("<uuid:public_id>/call/", views.conversation_call, name="conversation_call"),
    path("<uuid:public_id>/edit/", views.conversation_update, name="conversation_update"),
    path("<uuid:public_id>/rename/", views.conversation_rename, name="conversation_rename"),
    path("<uuid:public_id>/leave/", views.conversation_leave, name="conversation_leave"),
    path("<uuid:public_id>/disappearing/", views.conversation_set_disappearing, name="conversation_set_disappearing"),
    path("messages/<uuid:public_id>/edit/", views.message_edit, name="message_edit"),
    path("messages/<uuid:public_id>/delete/", views.message_delete, name="message_delete"),
    path("messages/<uuid:public_id>/react/", views.message_react, name="message_react"),
    path("<uuid:public_id>/flag/", views.conversation_flag, name="conversation_flag"),
    path("<uuid:public_id>/members/<int:member_pk>/role/", views.conversation_member_role, name="conversation_member_role"),
    path("<uuid:public_id>/members/<int:member_pk>/remove/", views.conversation_member_remove, name="conversation_member_remove"),
    path("<uuid:public_id>/voice/", views.conversation_send_voice, name="conversation_send_voice"),
    path("requests/", views.messagerequest_list, name="messagerequest_list"),
    path("requests/<int:pk>/<str:action>/", views.message_request_respond, name="message_request_respond"),
]
