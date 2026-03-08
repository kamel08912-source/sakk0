from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib import messages
from django.contrib.auth.forms import AuthenticationForm
from .forms import CustomUserCreationForm


def _get_post_auth_redirect(user):
    """
    Determine where to send a user after login/register based on their role
    and questionnaire completion status.
    
    - seeker / resident_host who hasn't completed questionnaire -> questionnaire
    - everyone else -> dashboard
    """
    if user.is_gatekeeper_required and not user.is_questionnaire_completed:
        return 'profiles:questionnaire'
    return 'join_requests:dashboard'


def register_view(request):
    if request.user.is_authenticated:
        return redirect(_get_post_auth_redirect(request.user))
    
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            # Auto-login immediately after registration
            login(request, user)
            messages.success(request, f'أهلاً بك {user.first_name or user.username}! تم إنشاء حسابك بنجاح.')
            return redirect(_get_post_auth_redirect(user))
    else:
        form = CustomUserCreationForm()
        
    return render(request, 'accounts/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect(_get_post_auth_redirect(request.user))
        
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f'مرحباً بعودتك، {user.first_name or user.username}!')
            return redirect(_get_post_auth_redirect(user))
        else:
            # Show a clear top-level error alert via Django messages
            messages.error(request, 'اسم المستخدم أو كلمة المرور غير صحيحة. يرجى المحاولة مرة أخرى.')
    else:
        form = AuthenticationForm()
        
    return render(request, 'accounts/login.html', {'form': form})


def logout_view(request):
    if request.method == 'POST':
        logout(request)
        messages.info(request, 'تم تسجيل الخروج بنجاح. نراك قريباً!')
        return redirect('core:landing')
    return redirect('core:landing')
