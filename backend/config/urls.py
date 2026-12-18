from django.contrib import admin
from django.urls import path
from routing.views import analyze_route_view

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/routes/analyze/", analyze_route_view),
]