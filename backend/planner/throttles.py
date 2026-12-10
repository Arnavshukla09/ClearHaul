from rest_framework.throttling import AnonRateThrottle


class PlacesThrottle(AnonRateThrottle):
    scope = "places"
    rate = "6/min"


class LivePlanThrottle(AnonRateThrottle):
    scope = "live-plan"
    rate = "3/min"

    def allow_request(self, request, view):
        if isinstance(request.data, dict) and request.data.get("mode", "live") != "live":
            return True
        return super().allow_request(request, view)
