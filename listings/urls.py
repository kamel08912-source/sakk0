"""URL configuration for the listings application."""

from django.urls import path
from . import views

app_name = 'listings'

urlpatterns = [
    path('', views.listing_list_view, name='list'),
    path('create/', views.create_listing_view, name='create'),
    path('my/', views.my_listings_view, name='my_listings'),
    path('<int:pk>/', views.listing_detail_view, name='detail'),
    path('<int:pk>/payment/', views.payment_view, name='payment'),
    path('<int:pk>/delete/', views.delete_listing_view, name='delete'),
]
