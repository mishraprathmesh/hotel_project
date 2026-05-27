from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    path('', views.gateway_router, name='home'),
    path('dashboard/ops/', views.staff_dashboard, name='staff_dashboard'),
    path('dashboard/booking/', views.customer_dashboard, name='customer_dashboard'),
    path('booking/create/', views.create_booking, name='create_booking'),
    path('dashboard/ops/add-room/', views.add_room_view, name='add_room'),
    path('dashboard/ops/bulk-add/', views.bulk_add_rooms_view, name='bulk_add_rooms'),
    # Auth Endpoints
    path('login/', auth_views.LoginView.as_view(template_name='room_mgmt/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    
    # NEW: Register App Path Route mapping
    path('register/', views.register_view, name='register'),
]