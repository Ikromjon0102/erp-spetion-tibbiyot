from django.contrib import admin

from .models import AiQuestion, AssistantAccess


@admin.register(AssistantAccess)
class AccessAdmin(admin.ModelAdmin):
    list_display = ('user', 'digest', 'digest_sent_on', 'created_at')
    raw_id_fields = ('user',)


@admin.register(AiQuestion)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'user', 'question', 'tools', 'cost', 'error')
    list_filter = ('created_at',)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
