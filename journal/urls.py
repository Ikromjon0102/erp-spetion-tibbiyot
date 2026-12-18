from django.urls import path

from exams import views_teacher as exam_views

from . import views, views_class, views_roster, views_stage

app_name = 'journal'
urlpatterns = [
    path('', views.teacher_home, name='teacher_home'),
    path('oquvchilar/', views_roster.home, name='roster'),
    path('oquvchilar/<int:gid>/', views_roster.group_view, name='roster_group'),
    path('oquvchilar/<int:gid>/yangi/', views_roster.add, name='roster_add'),
    path('oquvchilar/<int:gid>/<int:sid>/', views_roster.edit, name='roster_edit'),
    path('oquvchilar/<int:gid>/<int:sid>/chiqarish/', views_roster.remove, name='roster_remove'),
    path('oquvchilar/<int:gid>/<int:sid>/otkazish/', views_roster.move, name='roster_move'),
    path('bosqich/<int:gid>/', views_stage.stage, name='stage'),
    path('sinf/<int:gid>/', views_class.class_page, name='class_page'),
    path('imtihon/', exam_views.home, name='exam_home'),
    path('imtihon/<int:day_id>/<int:gid>/<int:sid>/', exam_views.sheet, name='exam_sheet'),
    path('api/status/', views.api_status, name='api_status'),
    path('api/taomnoma/', views.api_menus, name='api_menus'),
    path('api/elonlar/', views.api_news, name='api_news'),
    path('api/dars/<int:pk>/', views.api_lesson, name='api_lesson'),
    path('api/dars/<int:pk>/saqlash/', views.api_lesson_save, name='api_lesson_save'),
    path('api/baho/<int:pk>/', views.api_grade, name='api_grade'),
    path('api/jurnal/<int:pk>/', views.api_journal, name='api_journal'),
    path('api/baho/<int:pk>/saqlash/', views.api_grade_save, name='api_grade_save'),
    path('api/baho/<int:pk>/ochirish/', views.api_grade_delete, name='api_grade_delete'),
    path('api/vazifa/<int:pk>/', views.api_hw, name='api_hw'),
    path('api/vazifa/<int:pk>/saqlash/', views.api_hw_save, name='api_hw_save'),
    path('api/vazifa/<int:pk>/<int:hid>/yangilash/', views.api_hw_update, name='api_hw_update'),
    path('api/vazifa/<int:pk>/<int:hid>/ochirish/', views.api_hw_delete, name='api_hw_delete'),
]
