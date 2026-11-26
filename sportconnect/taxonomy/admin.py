from django.contrib import admin

from .models import Hashtag, Interest, Sport, UserInterest


@admin.register(Sport)
class SportAdmin(admin.ModelAdmin):
    list_display = ["name", "slug"]
    search_fields = ["name"]
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Interest)
class InterestAdmin(admin.ModelAdmin):
    list_display = ["name", "slug"]
    search_fields = ["name"]
    prepopulated_fields = {"slug": ("name",)}


@admin.register(UserInterest)
class UserInterestAdmin(admin.ModelAdmin):
    list_display = ["user", "interest", "sport"]
    list_filter = ["interest", "sport"]
    search_fields = ["user__username", "interest__name"]


@admin.register(Hashtag)
class HashtagAdmin(admin.ModelAdmin):
    list_display = ["name", "slug"]
    search_fields = ["name"]
    prepopulated_fields = {"slug": ("name",)}
