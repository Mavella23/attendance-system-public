from django.urls import path
from . import views

urlpatterns = [
    path("lecturer/", views.lecturer_home, name="lecturer_home"),
    path("session/<int:session_id>/seatmap/", views.seat_map, name="seat_map"),
    path("session/<int:session_id>/attendance/", views.set_attendance_status, name="set_attendance_status"),
    path("session/<int:session_id>/checkin/<int:seat_id>/", views.check_in, name="check_in"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("signup/", views.signup_view, name="signup"),
    path("student/", views.student_home, name="student_home"),
    path("course/<int:course_id>/choose-seat/", views.choose_seat, name="choose_seat"),
]
