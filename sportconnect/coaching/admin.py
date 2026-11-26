from django.contrib import admin

from .models import ClientMilestone, ClientNote, CoachingRelationship, TrainingPlanAssignment


@admin.register(CoachingRelationship)
class CoachingRelationshipAdmin(admin.ModelAdmin):
    list_display = ["coach", "client", "status", "focus", "started_on"]
    list_filter = ["status", "focus"]
    search_fields = ["coach__username", "client__username"]


@admin.register(TrainingPlanAssignment)
class TrainingPlanAssignmentAdmin(admin.ModelAdmin):
    list_display = ["plan", "relationship", "status", "due_on"]
    list_filter = ["status"]


@admin.register(ClientNote)
class ClientNoteAdmin(admin.ModelAdmin):
    list_display = ["author", "relationship", "is_private", "created_at"]
    list_filter = ["is_private"]


@admin.register(ClientMilestone)
class ClientMilestoneAdmin(admin.ModelAdmin):
    list_display = ["title", "relationship", "achieved", "achieved_on"]
    list_filter = ["achieved"]
