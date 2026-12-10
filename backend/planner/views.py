from django.conf import settings
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from .planning import build_plan
from .providers import ProviderError, find_places
from .serializers import PlanSerializer
from .throttles import LivePlanThrottle, PlacesThrottle


def exception_handler(exc, context):
    response = drf_exception_handler(exc, context)
    if response is not None:
        response.data = {"error": {"code": "invalid_request" if response.status_code == 400 else "request_error",
                                   "message": "Check the trip details and try again." if response.status_code == 400 else str(getattr(exc, "detail", "Request failed.")),
                                   "fields": response.data}}
    return response


def provider_error(error):
    return Response({"error": {"code": error.code, "message": str(error)}}, status=error.status)


@api_view(["GET"])
@throttle_classes([])
def health(request):
    return Response({"status": "ok", "routingConfigured": bool(settings.TOMTOM_API_KEY)})


@api_view(["GET"])
@throttle_classes([PlacesThrottle])
def places(request):
    query = request.query_params.get("q", "").strip()
    if len(query) < 3 or len(query) > 200:
        return Response({"error": {"code": "invalid_query", "message": "Enter between 3 and 200 characters."}}, status=400)
    try:
        return Response({"places": find_places(query)})
    except ProviderError as error:
        return provider_error(error)


@api_view(["POST"])
@throttle_classes([LivePlanThrottle])
def plan(request):
    serializer = PlanSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    try:
        return Response(build_plan(serializer.validated_data))
    except ProviderError as error:
        return provider_error(error)
