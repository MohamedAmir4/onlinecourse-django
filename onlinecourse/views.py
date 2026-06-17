from django.shortcuts import render, get_object_or_404, redirect
from django.http import HttpResponseRedirect
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.models import User
from django.urls import reverse

from .models import Course, Enrollment, Question, Choice, Submission


def registration_request(request):
    context = {}
    if request.method == 'GET':
        return render(request, 'onlinecourse/user_registration_bootstrap.html', context)
    elif request.method == 'POST':
        username = request.POST['username']
        password = request.POST['psw']
        first_name = request.POST['firstname']
        last_name = request.POST['lastname']
        user_exist = False
        try:
            User.objects.get(username=username)
            user_exist = True
        except:
            pass
        if not user_exist:
            user = User.objects.create_user(
                username=username, first_name=first_name,
                last_name=last_name, password=password
            )
            login(request, user)
            return redirect('onlinecourse:index')
        else:
            context['message'] = "User already exists."
            return render(request, 'onlinecourse/user_registration_bootstrap.html', context)


def login_request(request):
    context = {}
    if request.method == "POST":
        username = request.POST['username']
        password = request.POST['psw']
        user = authenticate(username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('onlinecourse:index')
        else:
            context['message'] = "Invalid username or password."
            return render(request, 'onlinecourse/user_login_bootstrap.html', context)
    else:
        return render(request, 'onlinecourse/user_login_bootstrap.html', context)


def logout_request(request):
    logout(request)
    return redirect('onlinecourse:index')


def index(request):
    courses = Course.objects.order_by('-total_enrollment')[:10]
    context = {'course_list': courses}
    if request.user.is_authenticated:
        courses_enrolled = Enrollment.objects.filter(user=request.user)
        for course in courses:
            if courses_enrolled.filter(course=course).exists():
                course.is_enrolled = True
    return render(request, 'onlinecourse/course_list_bootstrap.html', context)


def enroll(request, course_id):
    course = get_object_or_404(Course, pk=course_id)
    user = request.user
    if user.is_authenticated:
        if not Enrollment.objects.filter(user=user, course=course).exists():
            Enrollment.objects.create(user=user, course=course, mode='honor')
            course.total_enrollment += 1
            course.save()
    return HttpResponseRedirect(
        reverse(viewname='onlinecourse:course_details', args=(course.id,))
    )


def course_details(request, course_id):
    context = {}
    course = get_object_or_404(Course, pk=course_id)
    context['course'] = course
    return render(request, 'onlinecourse/course_details_bootstrap.html', context)


def submit(request, course_id):
    """Handle exam submission: record choices and redirect to results."""
    user = request.user
    course = get_object_or_404(Course, pk=course_id)
    enrollment = get_object_or_404(Enrollment, user=user, course=course)

    # Create submission
    submission = Submission.objects.create(enrollment=enrollment)

    # Collect submitted choice IDs from POST
    submitted_answers = []
    for key in request.POST:
        if key.startswith('choice'):
            choice_id = request.POST[key]
            submitted_answers.append(int(choice_id))

    # Add selected choices to submission
    selected_choices = Choice.objects.filter(id__in=submitted_answers)
    submission.choices.set(selected_choices)
    submission.save()

    return HttpResponseRedirect(
        reverse('onlinecourse:show_exam_result', args=(course_id, submission.id))
    )


def show_exam_result(request, course_id, submission_id):
    """Evaluate submission and display result."""
    course = get_object_or_404(Course, pk=course_id)
    submission = get_object_or_404(Submission, pk=submission_id)

    selected_ids = list(submission.choices.values_list('id', flat=True))
    questions = course.question_set.all()

    total_score = 0
    earned_score = 0
    results = []

    for question in questions:
        total_score += question.grade
        selected_for_q = [cid for cid in selected_ids
                          if question.choice_set.filter(id=cid).exists()]
        correct = question.is_correct(selected_for_q)
        if correct:
            earned_score += question.grade
        results.append({
            'question': question,
            'correct': correct,
            'selected_ids': selected_for_q,
        })

    passed = earned_score >= total_score * 0.6 if total_score > 0 else False

    context = {
        'course': course,
        'submission': submission,
        'total_score': total_score,
        'earned_score': earned_score,
        'passed': passed,
        'results': results,
    }
    return render(request, 'onlinecourse/exam_result_bootstrap.html', context)
