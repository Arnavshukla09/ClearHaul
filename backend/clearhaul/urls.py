from django.urls import path
from django.views.generic import TemplateView
from planner.views import health, places, plan

urlpatterns = [
    path("api/health", health),
    path("api/places", places),
    path("api/plan", plan),
    path("", TemplateView.as_view(template_name="index.html")),
]
