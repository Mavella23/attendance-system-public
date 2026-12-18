from django import forms

from .models import Session


class SessionScheduleForm(forms.ModelForm):
    class Meta:
        model = Session
        fields = ["date", "start_time", "end_time"]
        widgets = {
            "date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "start_time": forms.TimeInput(format="%H:%M", attrs={"type": "time"}),
            "end_time": forms.TimeInput(format="%H:%M", attrs={"type": "time"}),
        }

    def clean(self):
        cleaned_data = super().clean()
        start_time = cleaned_data.get("start_time")
        end_time = cleaned_data.get("end_time")
        if start_time is not None and end_time is not None and end_time <= start_time:
            self.add_error("end_time", "End time must be after start time.")
        return cleaned_data
