from django.urls import path

from . import views

urlpatterns = [
    path("", views.notification_list, name="notifications"),
    path("read/<int:pk>/", views.mark_read, name="notification_mark_read"),
    path("unread/<int:pk>/", views.mark_unread, name="notification_mark_unread"),
    path("mark-all-read/", views.mark_all_read, name="notification_mark_all_read"),
    path("clear-read/", views.clear_read, name="notification_clear_read"),
    path("api/status/", views.notification_status, name="notification_status"),
]
