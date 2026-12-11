from django.urls import path

from . import views

urlpatterns = [
    path("", views.home),
    path("health", views.HealthView.as_view()),
    path("transfers", views.TransferCollectionView.as_view()),
    path("transfers/<int:transfer_id>", views.TransferDetailView.as_view()),
    path("transfers/<int:transfer_id>/cancel", views.TransferCancelView.as_view()),
    path("quote", views.QuoteView.as_view()),
    path("customers", views.CustomerListView.as_view()),
    path("customers/<int:customer_id>/recipients", views.CustomerRecipientsView.as_view()),
    path("customers/<int:customer_id>/transfers", views.CustomerTransfersView.as_view()),
]
