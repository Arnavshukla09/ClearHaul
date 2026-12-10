import math
from datetime import timedelta

from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import serializers


class OffsetDateTimeField(serializers.DateTimeField):
    def to_internal_value(self, value):
        try:
            parsed = parse_datetime(value) if isinstance(value, str) else None
        except ValueError:
            parsed = None
        if parsed is None or timezone.is_naive(parsed):
            raise serializers.ValidationError("Include a timezone offset in the departure time.")
        return super().to_internal_value(value)


class FiniteFloatField(serializers.FloatField):
    def to_internal_value(self, value):
        if isinstance(value, bool):
            raise serializers.ValidationError("Enter a number.")
        result = super().to_internal_value(value)
        if not math.isfinite(result):
            raise serializers.ValidationError("Enter a finite number.")
        return result


class PlaceSerializer(serializers.Serializer):
    id = serializers.CharField(max_length=200)
    label = serializers.CharField(max_length=300)
    latitude = FiniteFloatField(min_value=-85, max_value=85)
    longitude = FiniteFloatField(min_value=-180, max_value=180)


class PlanSerializer(serializers.Serializer):
    origin = PlaceSerializer()
    destination = PlaceSerializer()
    departureAt = OffsetDateTimeField()
    loadLb = FiniteFloatField(min_value=0, max_value=100_000)
    spacingMiles = serializers.ChoiceField(choices=[10, 25, 50])
    mode = serializers.ChoiceField(choices=["live", "example"], default="live")

    def validate(self, attrs):
        now = timezone.now()
        if attrs["departureAt"] < now - timedelta(minutes=5):
            raise serializers.ValidationError({"departureAt": "Choose a departure time in the future."})
        if attrs["departureAt"] > now + timedelta(hours=48):
            raise serializers.ValidationError({"departureAt": "Choose a departure within the next 48 hours."})
        origin, destination = attrs["origin"], attrs["destination"]
        if abs(origin["latitude"] - destination["latitude"]) < 0.0001 and abs(
            origin["longitude"] - destination["longitude"]
        ) < 0.0001:
            raise serializers.ValidationError({"destination": "Choose a different destination."})
        if attrs["mode"] == "example" and (
            abs(origin["latitude"] - 41.8781) > 0.05
            or abs(origin["longitude"] + 87.6298) > 0.05
            or abs(destination["latitude"] - 42.3314) > 0.05
            or abs(destination["longitude"] + 83.0458) > 0.05
        ):
            raise serializers.ValidationError({"mode": "The example covers Chicago to Detroit. Switch to live routing for other places."})
        return attrs
