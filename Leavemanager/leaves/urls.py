from django.urls import path

from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('login/', views.login_view, name='login'),                       # employee login
    path('login/manager/', views.login_view, {'role': 'manager'}, name='manager_login'),
    path('logout/', views.logout_view, name='logout'),
    path('dashboard/', views.employee_dashboard, name='employee_dashboard'),
    path('apply/', views.apply_leave, name='apply_leave'),
    path('manager/', views.manager_dashboard, name='manager_dashboard'),
    path('manager/leave/<int:pk>/<str:action>/', views.decide_leave, name='decide_leave'),
]
