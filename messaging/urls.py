from django.urls import path
from . import views

app_name = 'messaging'

urlpatterns = [
    path('', views.thread_list_view, name='thread_list'),
    path('<int:pk>/', views.thread_detail_view, name='thread_detail'),
]
