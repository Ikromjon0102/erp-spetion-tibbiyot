from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.templatetags.static import static
from django.urls import include, path, re_path
from django.views.generic import RedirectView

from accounts import views as acc
from billing import views as billing_views
from accounts.photo_view import face_photo
from accounts import pwa, seo
from panel import views_gallery, views_meals

admin.site.site_header = 'Tibbiyot maktabi — boshqaruv'
admin.site.site_title = 'Tibbiyot maktabi'

from ops import views as ops_views
urlpatterns = [
    path('manifest.webmanifest', pwa.manifest, name='pwa_manifest'),
    path('sw.js', pwa.service_worker, name='pwa_sw'),
    path('robots.txt', seo.robots, name='robots'),
    path('favicon.ico', RedirectView.as_view(url=static('brand/favicon.ico'), permanent=True)),
    path('sitemap.xml', seo.sitemap, name='sitemap'),
    re_path(r'^google(?P<token>[0-9a-f]{8,32})\.html$', seo.google_file),
    path('admin/', admin.site.urls),
    path('panel/', include('panel.urls')),
    path('login/', acc.ThrottledLoginView.as_view(), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('parol/', acc.change_password, name='change_password'),
    path('vazifa/oqildi/', acc.homework_read, name='homework_read'),
    path('', acc.home, name='home'),
    path('oquvchi/<int:pk>/', acc.student_detail, name='student_detail'),
    path('oquvchi/<int:pk>/imtihon/', acc.student_exam, name='student_exam'),
    path('oquvchi/<int:pk>/chek/<int:pay>/', billing_views.receipt, name='receipt'),
    path('c/<str:token>/', billing_views.receipt_verify, name='receipt_verify'),   # chekdagi QR (ochiq)
    path('rasm/<int:pk>/', face_photo, name='face_photo'),
    path('taom/<int:pk>/rasm/', views_meals.dish_photo, name='dish_photo'),
    path('menyu/<int:pk>/rasm/', views_meals.menu_day_photo, name='menu_day_photo'),
    path('galereya/<int:pk>/', views_gallery.photo_file, name='gallery_photo'),
    path('ustoz/galereya/', include('gallery.urls')),
    path('ustoz/', include('journal.urls')),
    path('api/access/', include('access.urls')),
    path('ops/uptime/', ops_views.uptime_report, name='uptime_report'),     # tashqi kuzatuvchi (boshqa server)
    path('tg/', include('tgbot.urls')),
    path('elonlar/', include('notices.urls')),
    path('bildirishnoma/', include('push.urls')),
]
