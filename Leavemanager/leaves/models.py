from django.conf import settings
from django.contrib.auth.models import User
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from .utils import count_leave_days


class Profile(models.Model):
    """Extra information for every user: role, leave balance and login lock."""

    EMPLOYEE = 'employee'
    MANAGER = 'manager'
    ROLE_CHOICES = [(EMPLOYEE, 'Employee'), (MANAGER, 'Manager')]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default=EMPLOYEE)
    leave_balance = models.PositiveIntegerField(default=settings.INITIAL_LEAVE_BALANCE)
    failed_attempts = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f'{self.user.username} ({self.role})'

    @property
    def is_manager(self):
        return self.role == self.MANAGER

    @property
    def is_locked(self):
        return bool(self.locked_until and self.locked_until > timezone.now())


@receiver(post_save, sender=User)
def create_profile(sender, instance, created, **kwargs):
    """Every new user automatically gets a Profile (12 days of leave)."""
    if created:
        Profile.objects.get_or_create(user=instance)


class LeaveRequest(models.Model):
    PENDING = 'Pending'
    APPROVED = 'Approved'
    REJECTED = 'Rejected'
    STATUS_CHOICES = [(PENDING, 'Pending'), (APPROVED, 'Approved'), (REJECTED, 'Rejected')]

    employee = models.ForeignKey(User, on_delete=models.CASCADE, related_name='leave_requests')
    from_date = models.DateField()
    to_date = models.DateField()
    reason = models.TextField(max_length=300)
    days = models.PositiveIntegerField(default=0, editable=False)   # Sundays excluded
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PENDING)
    applied_on = models.DateTimeField(auto_now_add=True)
    decided_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name='decisions')
    decided_on = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-applied_on']

    def __str__(self):
        return f'{self.employee.username}: {self.from_date} to {self.to_date} ({self.status})'

    def save(self, *args, **kwargs):
        # the number of days is always calculated here, never typed in by hand
        self.days = count_leave_days(self.from_date, self.to_date)
        super().save(*args, **kwargs)
