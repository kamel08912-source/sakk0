"""URL configuration for the profiles application."""

from django.urls import path
from . import views

app_name = 'profiles'
urlpatterns = [
    path('questionnaire/', views.questionnaire_view, name='questionnaire'),
    path('me/', views.view_profile, name='view_profile'),
    path('edit/', views.edit_profile, name='edit_profile'),
    path('user/<int:user_id>/', views.view_profile, name='user_profile'),
]
