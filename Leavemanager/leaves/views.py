"""Views for the Leave Manager.

Sections:  1. login / logout   2. access control   3. employee pages   4. manager pages
"""
import time
from datetime import timedelta
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import LeaveRequestForm
from .models import LeaveRequest, Profile


# ------------------------------------------------------------------
# 1. LOGIN AND SESSION
# ------------------------------------------------------------------
def lockout_message(minutes_left):
    return f'Too many failed attempts. Login is blocked, try again in {minutes_left} minute(s).'


def block_login(profile, request):
    """Start the login block (for a known account, or for this browser if the name is unknown)."""
    seconds = settings.LOCKOUT_MINUTES * 60
    if profile:
        profile.failed_attempts = 0
        profile.locked_until = timezone.now() + timedelta(seconds=seconds)
        profile.save()
    else:
        request.session['guest_fails'] = 0
        request.session['guest_locked_until'] = time.time() + seconds
    return seconds


def count_failed_attempt(profile, request):
    """Add one failed attempt and return how many there are now."""
    if profile:
        profile.failed_attempts += 1
        profile.save()
        return profile.failed_attempts
    request.session['guest_fails'] = request.session.get('guest_fails', 0) + 1
    return request.session['guest_fails']


def login_view(request, role=Profile.EMPLOYEE):
    """Login page for ONE role. Employees and managers have separate login pages.
    Wrong details show an error, and 3 failed attempts block the login."""
    if request.user.is_authenticated:
        return redirect('home')

    error = None
    attempts_used = 0          # failed attempts so far (shown as 3 dots on the page)
    locked_seconds = 0         # more than 0 means login is blocked for this many seconds

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        user = User.objects.filter(username__iexact=username).first()
        profile = user.profile if user else None

        # 1. Is this account (or this browser, for unknown names) already blocked?
        guest_lock = request.session.get('guest_locked_until', 0)
        if profile and profile.is_locked:
            locked_seconds = int((profile.locked_until - timezone.now()).total_seconds()) + 1
        elif not profile and guest_lock > time.time():
            locked_seconds = int(guest_lock - time.time()) + 1
        else:
            # 2. Check the username and password
            account = authenticate(request, username=user.username if user else username,
                                   password=password)
            if account is None:
                attempts_used = count_failed_attempt(profile, request)
                if attempts_used >= settings.MAX_FAILED_ATTEMPTS:      # 3rd failure: block
                    locked_seconds = block_login(profile, request)
                else:
                    left = settings.MAX_FAILED_ATTEMPTS - attempts_used
                    error = f'Wrong username or password. {left} attempt(s) left before login is blocked.'
            elif account.profile.role != role:
                # right password, but the wrong login page for this kind of account
                kind = account.profile.get_role_display()
                article = 'an' if kind == 'Employee' else 'a'
                error = f'This is {article} {kind.lower()} account. Please use the {kind} login.'
            else:
                profile.failed_attempts = 0
                profile.locked_until = None
                profile.save()
                request.session.pop('guest_fails', None)
                login(request, account)
                return redirect('home')

        if locked_seconds:
            attempts_used = settings.MAX_FAILED_ATTEMPTS
            error = lockout_message(max(1, (locked_seconds + 59) // 60))

    return render(request, 'login.html', {
        'error': error,
        'role': role,
        'role_label': 'Manager' if role == Profile.MANAGER else 'Employee',
        'locked_seconds': locked_seconds,
        'attempts': [i < attempts_used for i in range(settings.MAX_FAILED_ATTEMPTS)],
    })


@require_POST
def logout_view(request):
    was_manager = request.user.is_authenticated and request.user.profile.is_manager
    logout(request)          # ends the session
    messages.success(request, 'You have been logged out.')
    return redirect('manager_login' if was_manager else 'login')


# ------------------------------------------------------------------
# 2. ACCESS CONTROL (only logged-in users, and only the right role)
# ------------------------------------------------------------------
def role_required(role):
    # logged-out visitors are sent to the login page that matches the page they asked for
    login_page = 'manager_login' if role == Profile.MANAGER else 'login'

    def decorator(view):
        @wraps(view)
        @login_required(login_url=login_page)
        def wrapper(request, *args, **kwargs):
            if request.user.profile.role != role:
                if role == Profile.EMPLOYEE:
                    messages.error(request, 'Managers cannot apply for leave.')
                    return redirect('manager_dashboard')
                messages.error(request, 'Only managers can open that page.')
                return redirect('employee_dashboard')
            return view(request, *args, **kwargs)
        return wrapper
    return decorator


@login_required
def home(request):
    """Send every user to the dashboard that matches their role."""
    if request.user.profile.is_manager:
        return redirect('manager_dashboard')
    return redirect('employee_dashboard')


# ------------------------------------------------------------------
# 3. EMPLOYEE PAGES
# ------------------------------------------------------------------
@role_required(Profile.EMPLOYEE)
def employee_dashboard(request):
    requests_list = request.user.leave_requests.all()
    balance = request.user.profile.leave_balance
    total = settings.INITIAL_LEAVE_BALANCE
    context = {
        'leave_requests': requests_list,
        'balance': balance,
        'total': total,
        'pips': [i < balance for i in range(max(total, balance))],   # True = day still available
        'used': max(total - balance, 0),
        'ring_offset': round(2 * 3.14159 * 54 * (1 - min(balance / total, 1)), 1),   # progress ring
        'pending_count': requests_list.filter(status=LeaveRequest.PENDING).count(),
        'approved_count': requests_list.filter(status=LeaveRequest.APPROVED).count(),
        'rejected_count': requests_list.filter(status=LeaveRequest.REJECTED).count(),
    }
    return render(request, 'employee_dashboard.html', context)


@role_required(Profile.EMPLOYEE)
def apply_leave(request):
    form = LeaveRequestForm(request.POST or None, employee=request.user)
    if request.method == 'POST' and form.is_valid():
        leave = form.save(commit=False)
        leave.employee = request.user
        leave.save()
        messages.success(request, f'Leave request submitted for {leave.days} working day(s). '
                                  'It is now waiting for approval.')
        return redirect('employee_dashboard')
    return render(request, 'apply_leave.html', {
        'form': form,
        'balance': request.user.profile.leave_balance,
    })


# ------------------------------------------------------------------
# 4. MANAGER PAGES
# ------------------------------------------------------------------
@role_required(Profile.MANAGER)
def manager_dashboard(request):
    pending = (LeaveRequest.objects.filter(status=LeaveRequest.PENDING)
               .select_related('employee', 'employee__profile').order_by('from_date'))
    for leave in pending:
        leave.enough_balance = leave.days <= leave.employee.profile.leave_balance
    recent = (LeaveRequest.objects.exclude(status=LeaveRequest.PENDING)
              .select_related('employee', 'decided_by').order_by('-decided_on')[:8])
    return render(request, 'manager_dashboard.html', {
        'pending': pending,
        'recent': recent,
        'approved_total': LeaveRequest.objects.filter(status=LeaveRequest.APPROVED).count(),
        'rejected_total': LeaveRequest.objects.filter(status=LeaveRequest.REJECTED).count(),
    })


@require_POST
@role_required(Profile.MANAGER)
def decide_leave(request, pk, action):
    """Approve or reject one pending request."""
    if action not in ('approve', 'reject'):
        return redirect('manager_dashboard')

    with transaction.atomic():
        leave = get_object_or_404(LeaveRequest.objects.select_for_update(), pk=pk)
        name = leave.employee.get_full_name() or leave.employee.username

        if leave.status != LeaveRequest.PENDING:
            messages.error(request, 'That request has already been decided.')
            return redirect('manager_dashboard')

        if action == 'approve':
            profile = Profile.objects.select_for_update().get(user=leave.employee)
            if leave.days > profile.leave_balance:           # Rule: block if days exceed balance
                messages.error(request, f'Cannot approve: {name} asked for {leave.days} day(s) '
                                        f'but only has {profile.leave_balance} left.')
                return redirect('manager_dashboard')
            profile.leave_balance -= leave.days              # Rule: balance is reduced on approval
            profile.save()
            leave.status = LeaveRequest.APPROVED
            messages.success(request, f'Approved {leave.days} day(s) for {name}. '
                                      f'Balance is now {profile.leave_balance}.')
        else:
            leave.status = LeaveRequest.REJECTED
            messages.success(request, f'Rejected the request from {name}.')

        leave.decided_by = request.user
        leave.decided_on = timezone.now()
        leave.save()
    return redirect('manager_dashboard')
