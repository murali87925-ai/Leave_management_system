"""Automated checks for every rule in the problem statement. Run:  python manage.py test"""
from datetime import date, timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import LeaveRequest, Profile
from .utils import count_leave_days


def next_weekday(weekday, after_days=1):
    """Return the next date (after `after_days` from today) that falls on `weekday` (Mon=0..Sun=6)."""
    d = date.today() + timedelta(days=after_days)
    while d.weekday() != weekday:
        d += timedelta(days=1)
    return d


class LeaveRulesTest(TestCase):
    def setUp(self):
        self.emp = User.objects.create_user('emp', password='pass12345')
        self.boss = User.objects.create_user('boss', password='pass12345')
        self.boss.profile.role = Profile.MANAGER
        self.boss.profile.save()

    # ---- 1. login and session ----
    def test_pages_need_login(self):
        for name in ['employee_dashboard', 'apply_leave', 'manager_dashboard']:
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 302)
            self.assertIn('/login/', r['Location'])

    def test_wrong_password_shows_error_and_blocks_after_3(self):
        for i in range(2):
            r = self.client.post(reverse('login'), {'username': 'emp', 'password': 'bad'})
            self.assertContains(r, 'Wrong username or password')
        r = self.client.post(reverse('login'), {'username': 'emp', 'password': 'bad'})
        self.assertContains(r, 'blocked')
        # even the correct password is refused now
        r = self.client.post(reverse('login'), {'username': 'emp', 'password': 'pass12345'})
        self.assertContains(r, 'blocked')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_unknown_username_also_blocked_after_3(self):
        for i in range(3):
            r = self.client.post(reverse('login'), {'username': 'ghost', 'password': 'x'})
        self.assertContains(r, 'blocked')

    def test_logout_ends_session(self):
        self.client.login(username='emp', password='pass12345')
        self.client.post(reverse('logout'))
        self.assertEqual(self.client.get(reverse('employee_dashboard')).status_code, 302)

    def test_employee_and_manager_have_separate_logins(self):
        # an employee cannot log in through the manager page, and the reverse
        r = self.client.post(reverse('manager_login'), {'username': 'emp', 'password': 'pass12345'})
        self.assertContains(r, 'employee account')
        self.assertNotIn('_auth_user_id', self.client.session)
        r = self.client.post(reverse('login'), {'username': 'boss', 'password': 'pass12345'})
        self.assertContains(r, 'manager account')
        self.assertNotIn('_auth_user_id', self.client.session)
        # the correct page works and goes to the right dashboard
        r = self.client.post(reverse('manager_login'), {'username': 'boss', 'password': 'pass12345'})
        self.assertRedirects(r, reverse('home'), fetch_redirect_response=False)
        self.client.post(reverse('logout'))
        r = self.client.post(reverse('login'), {'username': 'emp', 'password': 'pass12345'})
        self.assertRedirects(r, reverse('home'), fetch_redirect_response=False)

    def test_wrong_login_page_does_not_count_as_failed_attempt(self):
        for i in range(4):
            self.client.post(reverse('manager_login'), {'username': 'emp', 'password': 'pass12345'})
        r = self.client.post(reverse('login'), {'username': 'emp', 'password': 'pass12345'})
        self.assertRedirects(r, reverse('home'), fetch_redirect_response=False)

    def test_logged_out_manager_page_goes_to_manager_login(self):
        r = self.client.get(reverse('manager_dashboard'))
        self.assertIn('/login/manager/', r['Location'])

    # ---- 2. balance ----
    def test_new_employee_has_12_days(self):
        self.assertEqual(self.emp.profile.leave_balance, 12)

    # ---- 3. applying ----
    def apply(self, start, end, reason='Family function'):
        self.client.login(username='emp', password='pass12345')
        return self.client.post(reverse('apply_leave'),
                                {'from_date': start, 'to_date': end, 'reason': reason})

    def test_valid_request_is_pending(self):
        d = next_weekday(0, 2)
        self.apply(d, d + timedelta(days=1))
        self.assertEqual(LeaveRequest.objects.get().status, 'Pending')

    def test_from_date_in_past_rejected(self):
        y = date.today() - timedelta(days=1)
        r = self.apply(y, date.today())
        self.assertContains(r, 'cannot be in the past')
        self.assertEqual(LeaveRequest.objects.count(), 0)

    def test_to_before_from_rejected(self):
        d = next_weekday(1, 5)
        r = self.apply(d, d - timedelta(days=1))
        self.assertContains(r, 'cannot be before the from date')

    def test_overlap_with_pending_and_approved_rejected(self):
        d = next_weekday(0, 3)
        self.apply(d, d + timedelta(days=2))
        r = self.apply(d + timedelta(days=1), d + timedelta(days=4))
        self.assertContains(r, 'overlap')
        LeaveRequest.objects.update(status='Approved')
        r = self.apply(d, d)
        self.assertContains(r, 'overlap')
        # a rejected leave does NOT block new dates
        LeaveRequest.objects.update(status='Rejected')
        self.apply(d, d)
        self.assertEqual(LeaveRequest.objects.count(), 2)

    # ---- 4. approval ----
    def test_sundays_not_counted(self):
        mon = next_weekday(0, 1)
        self.assertEqual(count_leave_days(mon, mon + timedelta(days=6)), 6)   # Mon..Sun
        self.assertEqual(count_leave_days(next_weekday(6), next_weekday(6)), 0)

    def test_approval_reduces_balance(self):
        mon = next_weekday(0, 1)
        self.apply(mon, mon + timedelta(days=6))       # 6 working days
        leave = LeaveRequest.objects.get()
        self.assertEqual(leave.days, 6)
        self.client.login(username='boss', password='pass12345')
        self.client.post(reverse('decide_leave', args=[leave.pk, 'approve']))
        self.emp.profile.refresh_from_db()
        leave.refresh_from_db()
        self.assertEqual(self.emp.profile.leave_balance, 6)
        self.assertEqual(leave.status, 'Approved')

    def test_approval_blocked_when_days_exceed_balance(self):
        self.emp.profile.leave_balance = 2
        self.emp.profile.save()
        mon = next_weekday(0, 1)
        self.apply(mon, mon + timedelta(days=4))       # 5 days
        leave = LeaveRequest.objects.get()
        self.client.login(username='boss', password='pass12345')
        self.client.post(reverse('decide_leave', args=[leave.pk, 'approve']))
        leave.refresh_from_db()
        self.emp.profile.refresh_from_db()
        self.assertEqual(leave.status, 'Pending')
        self.assertEqual(self.emp.profile.leave_balance, 2)

    def test_reject_keeps_balance(self):
        d = next_weekday(2, 2)
        self.apply(d, d)
        leave = LeaveRequest.objects.get()
        self.client.login(username='boss', password='pass12345')
        self.client.post(reverse('decide_leave', args=[leave.pk, 'reject']))
        leave.refresh_from_db()
        self.emp.profile.refresh_from_db()
        self.assertEqual((leave.status, self.emp.profile.leave_balance), ('Rejected', 12))

    # ---- 5. dashboards ----
    def test_manager_cannot_apply(self):
        self.client.login(username='boss', password='pass12345')
        r = self.client.get(reverse('apply_leave'))
        self.assertRedirects(r, reverse('manager_dashboard'))

    def test_employee_cannot_approve(self):
        d = next_weekday(2, 2)
        self.apply(d, d)
        leave = LeaveRequest.objects.get()
        self.client.post(reverse('decide_leave', args=[leave.pk, 'approve']))
        leave.refresh_from_db()
        self.assertEqual(leave.status, 'Pending')

    def test_dashboards_show_data(self):
        d = next_weekday(2, 2)
        self.apply(d, d)
        r = self.client.get(reverse('employee_dashboard'))
        self.assertContains(r, 'Pending')
        self.assertContains(r, 'Leave balance')
        self.client.logout()
        self.client.login(username='boss', password='pass12345')
        r = self.client.get(reverse('manager_dashboard'))
        self.assertContains(r, 'Pending requests')
        self.assertContains(r, 'Approve')
