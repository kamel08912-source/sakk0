"""URL configuration for the join_requests application."""

from django.urls import path
from django.shortcuts import redirect
from . import views

app_name = 'join_requests'

urlpatterns = [
    path('', lambda request: redirect('join_requests:dashboard'), name='base_redirect'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('apply/<int:listing_id>/', views.apply_for_listing, name='apply'),
    path('handle/<int:request_id>/<str:action>/', views.handle_request, name='handle_request'),
]
