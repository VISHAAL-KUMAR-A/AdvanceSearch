from django.urls import path
from .views import (
    SearchView,
    SearchQueryListView,
    SearchQueryDetailView,
    SearchQueryStoresView,
    StoreListView,
    StoreDetailView,
)

urlpatterns = [
    # Main search endpoint
    path('search/', SearchView.as_view(), name='search'),

    # Search Query endpoints
    path('queries/', SearchQueryListView.as_view(), name='query-list'),
    path('queries/<int:pk>/', SearchQueryDetailView.as_view(), name='query-detail'),
    path('queries/<int:pk>/stores/',
         SearchQueryStoresView.as_view(), name='query-stores'),

    # Store endpoints
    path('stores/', StoreListView.as_view(), name='store-list'),
    path('stores/<int:pk>/', StoreDetailView.as_view(), name='store-detail'),
]
