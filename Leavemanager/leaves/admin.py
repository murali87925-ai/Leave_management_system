from django.contrib import admin
from django.utils import timezone

from .models import LeaveRequest, Profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'leave_balance', 'failed_attempts', 'locked_until')
    list_filter = ('role',)
    actions = ['unlock_accounts']

    @admin.action(description='Unlock selected accounts')
    def unlock_accounts(self, request, queryset):
        queryset.update(failed_attempts=0, locked_until=None)


@admin.register(LeaveRequest)
class LeaveRequestAdmin(admin.ModelAdmin):
    list_display = ('employee', 'from_date', 'to_date', 'days', 'status', 'applied_on')
    list_filter = ('status',)
