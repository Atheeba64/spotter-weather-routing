from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from .services import analyze_routes


@api_view(["POST"])
def analyze_route_view(request):
    data = request.data
    origin = data.get("origin", "").strip()
    destination = data.get("destination", "").strip()
    departure_time = data.get("departure_time", "")
    load_weight = float(data.get("load_weight", 0))
    sample_interval = int(data.get("sample_interval", 25))

    if not origin or not destination or not departure_time:
        return Response(
            {"error": "origin, destination, and departure_time are required."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if sample_interval not in (10, 25, 50):
        sample_interval = 25

    try:
        result = analyze_routes(origin, destination, departure_time, load_weight, sample_interval)
        return Response(result)
    except Exception as exc:
        return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)