from django.urls import path, re_path

from . import views

app_name = "minimalcss"

urlpatterns = [
    path("minimize", views.minimize, name="minimize"),
    re_path(r"^(.*)", views.catchall, name="catchall"),
]
