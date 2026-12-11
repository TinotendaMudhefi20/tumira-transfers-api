from django.urls import path

from . import views

urlpatterns = [
    path("health", views.HealthView.as_view()),
    path("transfers", views.TransferCollectionView.as_view()),
    path("transfers/<int:transfer_id>", views.TransferDetailView.as_view()),
    path("transfers/<int:transfer_id>/cancel", views.TransferCancelView.as_view()),
    path("customers/<int:customer_id>/transfers", views.CustomerTransfersView.as_view()),
]
