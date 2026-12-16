from django.contrib.auth import views as auth_views
from django.urls import path

from core import views

urlpatterns = [
    path('accounts/login/', auth_views.LoginView.as_view(), name='login'),
    path('accounts/logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('', views.dashboard, name='dashboard'),
    path('customers/', views.customer_list, name='customer_list'),
    path('customers/new/', views.customer_propose, name='customer_propose'),
    path('customers/<uuid:customer_id>/edit/', views.customer_update_propose, name='customer_update_propose'),
    path('equipment/', views.equipment_list, name='equipment_list'),
    path('equipment/new/', views.equipment_propose, name='equipment_propose'),
    path('equipment/<uuid:equipment_id>/edit/', views.equipment_update_propose, name='equipment_update_propose'),
    path('equipment/<uuid:equipment_id>/delete/', views.equipment_delete_propose, name='equipment_delete_propose'),
    path('proposals/<uuid:proposal_id>/', views.proposal_detail, name='proposal_detail'),
    path('proposals/<uuid:proposal_id>/approve/', views.proposal_approve, name='proposal_approve'),
    path('proposals/<uuid:proposal_id>/execute/', views.proposal_execute, name='proposal_execute'),
    path('proposals/<uuid:proposal_id>/reject/', views.proposal_reject, name='proposal_reject'),
    path('chat/', views.chat, name='chat'),
]
