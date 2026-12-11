from django.urls import include, path

urlpatterns = [
    path("", include("transfers.urls")),
]

# JSON error pages, so unknown URLs and crashes use the same envelope as the API.
handler404 = "transfers.errors.json_not_found"
handler500 = "transfers.errors.json_server_error"
