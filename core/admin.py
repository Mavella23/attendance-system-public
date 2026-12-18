from django.contrib import admin
from django.contrib import admin
from .models import Venue, Seat, Student, Course, Session, SeatAssignment, Attendance

admin.site.register(Venue)
admin.site.register(Seat)
admin.site.register(Student)
admin.site.register(Course)
admin.site.register(Session)
admin.site.register(SeatAssignment)
admin.site.register(Attendance)# Register your models here.
