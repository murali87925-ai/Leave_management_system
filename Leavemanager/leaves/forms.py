from datetime import date

from django import forms

from .models import LeaveRequest
from .utils import count_leave_days


class LeaveRequestForm(forms.ModelForm):
    """Form used by an employee to apply for leave. All date rules are checked here."""

    class Meta:
        model = LeaveRequest
        fields = ['from_date', 'to_date', 'reason']
        widgets = {
            'from_date': forms.DateInput(attrs={'type': 'date'}),
            'to_date': forms.DateInput(attrs={'type': 'date'}),
            'reason': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Briefly say why you need leave'}),
        }

    def __init__(self, *args, employee=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.employee = employee
        today = date.today().isoformat()
        self.fields['from_date'].widget.attrs['min'] = today
        self.fields['to_date'].widget.attrs['min'] = today

    def clean_from_date(self):
        from_date = self.cleaned_data['from_date']
        if from_date < date.today():                       # Rule: from date cannot be in the past
            raise forms.ValidationError('The from date cannot be in the past.')
        return from_date

    def clean_reason(self):
        reason = self.cleaned_data['reason'].strip()
        if len(reason) < 3:
            raise forms.ValidationError('Please give a reason for the leave.')
        return reason

    def clean(self):
        cleaned = super().clean()
        from_date = cleaned.get('from_date')
        to_date = cleaned.get('to_date')
        if not from_date or not to_date:
            return cleaned

        if to_date < from_date:                            # Rule: to date cannot be before from date
            self.add_error('to_date', 'The to date cannot be before the from date.')
            return cleaned

        if count_leave_days(from_date, to_date) == 0:      # only Sundays selected
            raise forms.ValidationError('These dates are all Sundays, which are not counted as leave. '
                                        'Please choose working days.')

        # Rule: no overlap with an existing Pending or Approved leave
        overlap = LeaveRequest.objects.filter(
            employee=self.employee,
            status__in=[LeaveRequest.PENDING, LeaveRequest.APPROVED],
            from_date__lte=to_date,
            to_date__gte=from_date,
        ).first()
        if overlap:
            raise forms.ValidationError(
                f'These dates overlap with your {overlap.status.lower()} leave '
                f'from {overlap.from_date:%d %b %Y} to {overlap.to_date:%d %b %Y}.')
        return cleaned
