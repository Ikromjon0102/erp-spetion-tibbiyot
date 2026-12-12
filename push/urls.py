from django.urls import path

from . import views

app_name = 'push'
urlpatterns = [
    path('obuna/', views.subscribe, name='subscribe'),
    path('bekor/', views.unsubscribe, name='unsubscribe'),
]
