from django.db import models
from django.contrib.auth.models import User


class Venue(models.Model):
    name = models.CharField(max_length=100)
    total_seats = models.PositiveIntegerField()

    def __str__(self):
        return self.name


class Seat(models.Model):
    SECTION_CHOICES = [
        ("left", "Left"),
        ("center", "Center"),
        ("right", "Right"),
    ]

    venue = models.ForeignKey(Venue, on_delete=models.CASCADE, related_name="seats")
    section = models.CharField(max_length=10, choices=SECTION_CHOICES)
    row_number = models.PositiveIntegerField()
    seat_in_row = models.PositiveIntegerField()

    class Meta:
        unique_together = ("venue", "section", "row_number", "seat_in_row")
        ordering = ["section", "row_number", "seat_in_row"]

    def __str__(self):
        return f"{self.venue.name} - {self.get_section_display()} R{self.row_number}S{self.seat_in_row}"


class Student(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True)
    name = models.CharField(max_length=100)
    registration_no = models.CharField(max_length=20, unique=True)

    def __str__(self):
        return self.name


class Course(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=20, unique=True)

    def __str__(self):
        return f"{self.code} - {self.name}"


class Session(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="sessions")
    venue = models.ForeignKey(Venue, on_delete=models.CASCADE, related_name="sessions")
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    attendance_open = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.course.code} - {self.date}"


class SeatAssignment(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="seat_assignments")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="seat_assignments")
    seat = models.ForeignKey(Seat, on_delete=models.CASCADE, related_name="assignments")

    class Meta:
        unique_together = [
            ("student", "course"),
            ("seat", "course"),
        ]

    def __str__(self):
        return f"{self.student.name} - {self.seat} ({self.course.code})"


class Attendance(models.Model):
    STATUS_CHOICES = [
        ("present", "Present"),
        ("absent", "Absent"),
    ]

    session = models.ForeignKey(Session, on_delete=models.CASCADE, related_name="attendance_records")
    seat_assignment = models.ForeignKey(SeatAssignment, on_delete=models.CASCADE, related_name="attendance_records")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="absent")
    signed_in_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("session", "seat_assignment")

    def __str__(self):
        return f"{self.seat_assignment} - {self.session} - {self.status}"
