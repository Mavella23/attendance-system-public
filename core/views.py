from django.contrib import messages
from django.contrib.auth import SESSION_KEY, authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.sessions.models import Session as LoginSession
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import Http404, HttpResponseBadRequest, HttpResponseForbidden
from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from .forms import SessionScheduleForm
from .models import Session, Seat, Attendance, SeatAssignment, Student, Course

# Venues whose rows are split into groups by a "space" (venue name -> rows per group)
ROW_GAP_VENUES = {
    "Block 18": 7,
    "Block 20": 7,
}


@login_required
def lecturer_home(request):
    if not request.user.is_staff:
        return redirect("student_home")

    sessions = Session.objects.select_related("course", "venue").order_by("-date", "-start_time")
    return render(request, "core/lecturer_home.html", {"sessions": sessions})


@login_required
@require_http_methods(["GET", "POST"])
def seat_map(request, session_id):
    if not request.user.is_staff:
        if request.method == "POST":
            return HttpResponseForbidden()
        return redirect("student_home")

    session = get_object_or_404(Session.objects.select_related("course", "venue"), pk=session_id)
    schedule_form = SessionScheduleForm(
        request.POST if request.method == "POST" else None, instance=session,
    )
    if request.method == "POST" and schedule_form.is_valid():
        session.save(update_fields=SessionScheduleForm.Meta.fields)
        messages.success(request, "Session schedule saved.")
        return redirect("seat_map", session_id=session_id)

    seats = Seat.objects.filter(venue=session.venue).order_by("section", "row_number", "seat_in_row")

    # All seat assignments for this course in this venue (one query)
    assignments = list(
        SeatAssignment.objects.filter(course=session.course, seat__venue=session.venue)
        .select_related("student")
        .order_by("student__name", "student__registration_no")
    )
    assignment_by_seat = {a.seat_id: a for a in assignments}

    # IDs of assignments that have signed in for this session (one query)
    present_assignment_ids = set(
        Attendance.objects.filter(session=session, status="present")
        .values_list("seat_assignment_id", flat=True)
    )

    present_students = []
    absent_students = []
    student_user_ids = set()
    for assignment in assignments:
        if assignment.id in present_assignment_ids:
            present_students.append(assignment.student)
        else:
            absent_students.append(assignment.student)
        if assignment.student.user_id is not None:
            student_user_ids.add(str(assignment.student.user_id))

    logged_in_user_ids = set()
    if student_user_ids:
        active_logins = LoginSession.objects.filter(expire_date__gt=timezone.now())
        for login_session in active_logins.iterator():
            user_id = login_session.get_decoded().get(SESSION_KEY)
            if user_id in student_user_ids:
                logged_in_user_ids.add(user_id)
            if logged_in_user_ids == student_user_ids:
                break

    sections = {}
    for seat in seats:
        assignment = assignment_by_seat.get(seat.id)
        is_present = assignment is not None and assignment.id in present_assignment_ids
        sections.setdefault(seat.section, {})
        sections[seat.section].setdefault(seat.row_number, [])
        sections[seat.section][seat.row_number].append({
            "seat": seat,
            "is_present": is_present,
        })

    section_order = ["left", "center", "right"]
    section_labels = {"left": "Left", "center": "Center", "right": "Right"}
    grouped_sections = []
    for key in section_order:
        if key in sections:
            rows = [sections[key][row_num] for row_num in sorted(sections[key].keys())]
            grouped_sections.append({"label": section_labels[key], "rows": rows})

    context = {
        "session": session,
        "schedule_form": schedule_form,
        "grouped_sections": grouped_sections,
        "present_students": present_students,
        "absent_students": absent_students,
        "assigned_count": len(assignments),
        "logged_in_count": len(logged_in_user_ids),
        "gap_every": ROW_GAP_VENUES.get(session.venue.name, 0),
    }
    return render(request, "core/seat_map.html", context)


@login_required
@require_POST
def set_attendance_status(request, session_id):
    if not request.user.is_staff:
        return HttpResponseForbidden()

    action = request.POST.get("action")
    if action not in ("open", "close"):
        return HttpResponseBadRequest("Choose whether to open or close attendance.")

    updated = Session.objects.filter(pk=session_id).update(attendance_open=action == "open")
    if not updated:
        raise Http404
    return redirect("seat_map", session_id=session_id)


@login_required
@require_POST
def check_in(request, session_id, seat_id):
    session = get_object_or_404(Session, id=session_id)
    seat_assignment = get_object_or_404(
        SeatAssignment,
        seat_id=seat_id,
        seat__venue_id=session.venue_id,
        course=session.course,
        student__user=request.user,
    )
    with transaction.atomic():
        # Lock the open session for this write so closing and check-in are serialized on SQLite too.
        if not Session.objects.filter(pk=session.pk, attendance_open=True).update(attendance_open=True):
            messages.error(request, "This check-in could not be recorded because attendance is closed.")
            return redirect("student_home")

        attendance, created = Attendance.objects.get_or_create(
            session=session,
            seat_assignment=seat_assignment,
            defaults={"status": "present", "signed_in_at": timezone.now()},
        )
        if not created and attendance.status != "present":
            attendance.status = "present"
            attendance.signed_in_at = timezone.now()
            attendance.save(update_fields=["status", "signed_in_at"])
    return redirect("student_home")


def login_view(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            if user.is_staff:
                return redirect("lecturer_home")
            return redirect("student_home")
        return render(request, "core/login.html", {"error": "Invalid credentials"})
    return render(request, "core/login.html")


def logout_view(request):
    logout(request)
    return redirect("login")


def signup_view(request):
    if request.method == "POST":
        registration_no = request.POST.get("registration_no", "").strip()
        username = request.POST.get("username")
        password = request.POST.get("password")

        student = Student.objects.filter(registration_no=registration_no).first()
        if student is None:
            try:
                student = Student.objects.get(registration_no__iexact=registration_no)
            except Student.DoesNotExist:
                return render(request, "core/signup.html", {
                    "error": "Registration number not found in the system. Contact your Admin."
                })
            except Student.MultipleObjectsReturned:
                return render(request, "core/signup.html", {
                    "error": "Enter your registration number exactly as it appears on your student record."
                })

        if student.user is not None:
            return render(request, "core/signup.html", {
                "error": "This registration number already has an account. Try logging in instead."
            })

        if User.objects.filter(username=username).exists():
            return render(request, "core/signup.html", {
                "error": "This username is already taken, please choose another."
            })

        user = User.objects.create_user(username=username, password=password)
        student.user = user
        student.save()

        login(request, user)
        return redirect("student_home")

    return render(request, "core/signup.html")


@login_required
def student_home(request):
    if request.user.is_staff:
        return redirect("lecturer_home")

    student = get_object_or_404(Student, user=request.user)

    assignments = {
        assignment.course_id: assignment
        for assignment in SeatAssignment.objects.filter(student=student).select_related("seat")
    }

    unassigned_courses = Course.objects.exclude(id__in=assignments)

    visible_sessions = Session.objects.filter(
        Q(date=timezone.localdate()) | Q(attendance_open=True),
        course_id__in=assignments,
    ).select_related("course", "venue").order_by("-attendance_open", "date", "start_time", "pk")
    present_sessions = set(
        Attendance.objects.filter(
            session__in=visible_sessions, seat_assignment__student=student, status="present",
        ).values_list("session_id", flat=True)
    )

    session_rows = []
    for session in visible_sessions:
        seat = assignments[session.course_id].seat
        session_rows.append({
            "session": session,
            "seat": seat if seat.venue_id == session.venue_id else None,
            "is_present": session.pk in present_sessions,
        })

    context = {
        "student": student,
        "session_rows": session_rows,
        "unassigned_courses": unassigned_courses,
    }
    return render(request, "core/student_home.html", context)


@login_required
def choose_seat(request, course_id):
    student = get_object_or_404(Student, user=request.user)
    course = get_object_or_404(Course, id=course_id)

    existing = SeatAssignment.objects.filter(student=student, course=course).first()
    if existing:
        return redirect("student_home")

    session = (
        Session.objects.filter(
            Q(date__gte=timezone.localdate()) | Q(attendance_open=True),
            course=course,
        )
        .select_related("venue")
        .order_by("-attendance_open", "date", "start_time", "pk")
        .first()
    )
    if not session:
        return render(request, "core/choose_seat.html", {
            "course": course, "error": "No upcoming session is scheduled for this course."
        })

    venue = session.venue
    all_seats = Seat.objects.filter(venue=venue).order_by("section", "row_number", "seat_in_row")
    taken_seat_ids = set(SeatAssignment.objects.filter(course=course).values_list("seat_id", flat=True))

    error = None
    if request.method == "POST":
        try:
            seat_id = int(request.POST.get("seat_id", ""))
        except ValueError:
            seat_id = None
        seat = all_seats.filter(pk=seat_id).first()
        if seat is None:
            error = "Please choose a seat from this venue."
        elif seat.pk not in taken_seat_ids:
            try:
                SeatAssignment.objects.create(student=student, course=course, seat=seat)
            except IntegrityError:
                if SeatAssignment.objects.filter(student=student, course=course).exists():
                    return redirect("student_home")
                if not SeatAssignment.objects.filter(course=course, seat=seat).exists():
                    raise
                taken_seat_ids.add(seat.pk)
                error = "That seat was just taken. Please choose another."
            else:
                return redirect("student_home")
        else:
            error = "That seat was just taken. Please choose another."

    sections = {}
    for seat in all_seats:
        sections.setdefault(seat.section, {})
        sections[seat.section].setdefault(seat.row_number, [])
        sections[seat.section][seat.row_number].append(seat)

    section_order = ["left", "center", "right"]
    section_labels = {"left": "Left", "center": "Center", "right": "Right"}
    grouped_sections = []
    for key in section_order:
        if key in sections:
            rows = [sections[key][row_num] for row_num in sorted(sections[key].keys())]
            grouped_sections.append({"label": section_labels[key], "rows": rows})

    return render(request, "core/choose_seat.html", {
        "course": course,
        "venue": venue,
        "grouped_sections": grouped_sections,
        "taken_seat_ids": taken_seat_ids,
        "gap_every": ROW_GAP_VENUES.get(venue.name, 0),
        "error": error,
    })
