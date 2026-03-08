"""URL configuration for the core application."""

from django.urls import path
from . import views

app_name = 'core'
urlpatterns = [
    path('', views.landing_page, name='landing'),
    path('notifications/', views.notifications_view, name='notifications'),
]
