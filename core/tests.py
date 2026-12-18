from datetime import time, timedelta

from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Attendance, Course, Seat, SeatAssignment, Session, Student, Venue


class SignupTests(TestCase):
    def test_signup_accepts_registration_number_with_different_case_and_outer_spaces(self):
        student = Student.objects.create(name="Test Student", registration_no="TEST-SEAT-001")

        response = self.client.post(reverse("signup"), {
            "registration_no": " test-seat-001 ",
            "username": "test_student",
            "password": "test-password",
        })

        self.assertRedirects(response, reverse("student_home"))
        student.refresh_from_db()
        self.assertEqual(student.user.username, "test_student")


class LoginTests(TestCase):
    def test_invalid_credentials_show_error_and_leave_student_signed_out(self):
        User.objects.create_user("student", password="correct-password")

        for username, password in [
            ("student", "wrong-password"),
            ("unknown-student", "correct-password"),
        ]:
            with self.subTest(username=username):
                response = self.client.post(reverse("login"), {
                    "username": username,
                    "password": password,
                })
                self.assertContains(response, "Invalid credentials")
                self.assertNotIn("_auth_user_id", self.client.session)


class AttendanceFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("student")
        cls.lecturer = User.objects.create_user("lecturer", is_staff=True)
        cls.student = Student.objects.create(user=cls.user, name="Student", registration_no="001")
        cls.course = Course.objects.create(name="Computing", code="CS101")
        cls.venue = Venue.objects.create(name="Current Venue", total_seats=1)
        cls.other_venue = Venue.objects.create(name="Previous Venue", total_seats=1)
        cls.seat = Seat.objects.create(venue=cls.venue, section="left", row_number=1, seat_in_row=1)
        cls.other_seat = Seat.objects.create(
            venue=cls.other_venue, section="left", row_number=1, seat_in_row=1,
        )
        cls.session = Session.objects.create(
            course=cls.course, venue=cls.venue, date=timezone.localdate(),
            start_time=time(9), end_time=time(10),
        )
        cls.previous_session = Session.objects.create(
            course=cls.course, venue=cls.other_venue, date=cls.session.date - timedelta(days=1),
            start_time=time(9), end_time=time(10),
        )

    def setUp(self):
        self.client.force_login(self.user)
        self.choose_url = reverse("choose_seat", args=[self.course.pk])
        self.check_in_url = reverse("check_in", args=[self.session.pk, self.seat.pk])
        self.status_url = reverse("set_attendance_status", args=[self.session.pk])

    def test_student_reserves_a_seat_and_lecturer_sees_check_in(self):
        self.client.force_login(self.lecturer)
        self.assertRedirects(
            self.client.post(self.status_url, {"action": "open"}),
            reverse("seat_map", args=[self.session.pk]),
        )
        self.client.force_login(self.user)
        response = self.client.get(self.choose_url)
        self.assertContains(response, self.venue.name)
        self.assertContains(response, f'name="seat_id" value="{self.seat.pk}"')
        self.assertNotContains(response, self.other_venue.name)

        response = self.client.post(self.choose_url, {"seat_id": self.seat.pk}, follow=True)
        self.assertContains(response, "Left R1S1")
        self.assertContains(response, "Attendance is open.")

        self.assertEqual(self.client.get(self.check_in_url).status_code, 405)
        self.assertFalse(Attendance.objects.exists())
        response = self.client.post(self.check_in_url, follow=True)
        self.assertContains(response, "You are marked present.")
        attendance = Attendance.objects.get()
        self.assertEqual(attendance.session, self.session)
        self.assertEqual(attendance.seat_assignment.student, self.student)
        self.assertIsNotNone(attendance.signed_in_at)
        self.client.post(self.check_in_url)
        self.assertEqual(Attendance.objects.get().signed_in_at, attendance.signed_in_at)

        self.client.force_login(self.lecturer)
        self.client.post(self.status_url, {"action": "close"})
        response = self.client.get(reverse("seat_map", args=[self.session.pk]))
        self.assertContains(response, "Students Present (1)")
        self.assertContains(response, "Student (001)")
        self.assertContains(response, 'class="map-seat present"')
        self.assertContains(response, "Attendance is closed.")

    def test_student_cannot_choose_a_seat_in_another_venue(self):
        response = self.client.post(self.choose_url, {"seat_id": self.other_seat.pk})
        self.assertContains(response, "Please choose a seat from this venue.")
        self.assertFalse(SeatAssignment.objects.exists())

    def test_seat_already_chosen_by_another_student_cannot_be_reserved(self):
        other_student = Student.objects.create(name="Other Student", registration_no="002")
        existing = SeatAssignment.objects.create(
            student=other_student, course=self.course, seat=self.seat,
        )

        response = self.client.get(self.choose_url)
        self.assertContains(response, 'type="button" disabled')
        self.assertNotContains(response, f'name="seat_id" value="{self.seat.pk}"')

        response = self.client.post(self.choose_url, {"seat_id": self.seat.pk})
        self.assertContains(response, "That seat was just taken. Please choose another.")
        self.assertEqual(SeatAssignment.objects.get(course=self.course), existing)

    def test_existing_assignment_for_another_venue_does_not_enable_check_in(self):
        Session.objects.filter(pk=self.session.pk).update(attendance_open=True)
        SeatAssignment.objects.create(student=self.student, course=self.course, seat=self.other_seat)

        response = self.client.get(reverse("student_home"))
        self.assertContains(response, "You have no assigned seat in this venue.")
        self.assertNotContains(response, "Sign In")

        current_url = reverse("check_in", args=[self.session.pk, self.other_seat.pk])
        self.assertEqual(self.client.post(current_url).status_code, 404)
        self.assertFalse(Attendance.objects.exists())

    def test_closed_attendance_blocks_check_in_and_students_cannot_open_it(self):
        SeatAssignment.objects.create(student=self.student, course=self.course, seat=self.seat)

        self.assertEqual(self.client.post(self.status_url, {"action": "open"}).status_code, 403)
        response = self.client.get(reverse("student_home"))
        self.assertContains(response, "Attendance is closed.")
        self.assertNotContains(response, "Sign In")
        response = self.client.post(self.check_in_url, follow=True)
        self.assertContains(response, "This check-in could not be recorded because attendance is closed.")
        self.assertFalse(Attendance.objects.exists())

    def test_lecturer_can_open_reopen_and_close_a_session_outside_its_scheduled_date(self):
        SeatAssignment.objects.create(student=self.student, course=self.course, seat=self.other_seat)
        status_url = reverse("set_attendance_status", args=[self.previous_session.pk])
        check_in_url = reverse("check_in", args=[self.previous_session.pk, self.other_seat.pk])

        self.client.force_login(self.lecturer)
        self.assertEqual(self.client.get(status_url).status_code, 405)
        self.client.post(status_url, {"action": "open"})
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse("student_home")), check_in_url)

        self.client.force_login(self.lecturer)
        self.client.post(status_url, {"action": "close"})
        self.client.force_login(self.user)
        self.client.post(check_in_url)
        self.assertFalse(Attendance.objects.exists())

        self.client.force_login(self.lecturer)
        self.client.post(status_url, {"action": "open"})
        self.client.force_login(self.user)
        response = self.client.post(check_in_url, follow=True)
        self.assertContains(response, "You are marked present.")
        self.assertTrue(Attendance.objects.filter(session=self.previous_session, status="present").exists())

    def test_only_lecturer_can_save_a_valid_schedule(self):
        url = reverse("seat_map", args=[self.session.pk])
        updated_date = self.session.date + timedelta(days=1)
        schedule = {"date": updated_date.isoformat(), "start_time": "14:15", "end_time": "15:30"}
        self.assertEqual(self.client.post(url, schedule).status_code, 403)

        self.client.force_login(self.lecturer)
        self.assertContains(self.client.post(url, {**schedule, "end_time": "14:00"}),
                            "End time must be after start time.")
        self.session.refresh_from_db()
        self.assertEqual(self.session.start_time, time(9))

        response = self.client.post(url, schedule, follow=True)
        self.assertContains(response, "Session schedule saved.")
        self.session.refresh_from_db()
        self.assertEqual(self.session.date, updated_date)
        self.assertEqual(self.session.start_time, time(14, 15))
        self.assertEqual(self.session.end_time, time(15, 30))
        self.assertFalse(self.session.attendance_open)

    def test_report_counts_unique_logins_and_lists_present_and_absent_students(self):
        absent_user = User.objects.create_user("absent")
        absent_student = Student.objects.create(
            name="Absent Student", registration_no="002", user=absent_user,
        )
        second_seat = Seat.objects.create(
            venue=self.venue, section="left", row_number=1, seat_in_row=2,
        )
        SeatAssignment.objects.create(student=absent_student, course=self.course, seat=second_seat)
        assignment = SeatAssignment.objects.create(
            student=self.student, course=self.course, seat=self.seat,
        )
        Attendance.objects.create(session=self.session, seat_assignment=assignment, status="present")
        absent_client = Client()
        absent_client.force_login(absent_user)
        second_device = Client()
        second_device.force_login(absent_user)
        self.client.logout()

        self.client.force_login(self.lecturer)
        url = reverse("seat_map", args=[self.session.pk])
        response = self.client.get(url)
        self.assertEqual(response.context["logged_in_count"], 1)
        self.assertEqual(response.context["present_students"], [self.student])
        self.assertEqual(response.context["absent_students"], [absent_student])
        self.assertContains(response, "Students Present (1)")
        self.assertContains(response, "Student (001)")
        self.assertContains(response, "Students Absent (1)")
        self.assertContains(response, "Absent Student (002)")
        absent_client.logout()
        second_device.logout()
        self.assertEqual(self.client.get(url).context["logged_in_count"], 0)
