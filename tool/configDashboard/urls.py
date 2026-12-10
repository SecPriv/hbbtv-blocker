from django.urls import path

from . import views

urlpatterns = [
    path("", views.index, name="index"),
    path("blocklist/", views.blocklist, name="blocklist"),
    path("about/", views.about, name="about"),
    path("api/settings", views.update_settings, name="update_settings"),
    path("api/blocklist", views.update_blocklist, name="update_blocklist"),
]
