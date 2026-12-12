from django.contrib import admin

from .models import StageReminder, Subscription


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ('user', 'device', 'created_at', 'last_sent_at')
    search_fields = ('user__username', 'user__first_name', 'user__last_name')
    readonly_fields = ('endpoint', 'p256dh', 'auth')


@admin.register(StageReminder)
class StageReminderAdmin(admin.ModelAdmin):
    list_display = ('group', 'ends_on', 'days_left', 'sent_at')
