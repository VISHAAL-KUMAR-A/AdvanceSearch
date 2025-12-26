from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db import transaction

from .models import SearchQuery, Store, SearchResult
from .serializers import (
    SearchQuerySerializer,
    StoreSerializer,
    SearchRequestSerializer,
    StoreDetailSerializer
)
from .services import SearchService


class SearchView(APIView):
    """
    Main search endpoint for store search
    """

    def post(self, request):
        """
        Handle search requests

        Request body:
        {
            "query": "I am searching for black color phones with a range of 8k to 25k in whitefield Bangalore"
        }
        """
        # Validate request data
        serializer = SearchRequestSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(
                {'error': 'Invalid request data', 'details': serializer.errors},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Perform search
            search_service = SearchService()
            search_results = search_service.search(serializer.validated_data)

            # Save search query to database
            with transaction.atomic():
                # Create SearchQuery
                parsed_query = search_results['parsed_query']

                search_query = SearchQuery.objects.create(
                    product_name=parsed_query['product_name'],
                    product_description=parsed_query.get(
                        'product_description', ''),
                    filters=parsed_query.get('filters', {}),
                    locations=parsed_query.get('locations', []),
                    raw_query=parsed_query.get(
                        'raw_query', serializer.validated_data.get('query'))
                )

            # Prepare response
            response_data = {
                'query_id': search_query.id,
                'product_name': parsed_query['product_name'],
                'filters_applied': parsed_query.get('filters', {}),
                'locations_searched': parsed_query.get('locations', []),
                'products_found': search_results['products'],
                'stores_found': search_results.get('stores', []),
                'total_products': search_results['total_products'],
                'total_stores_searched': search_results['total_stores_searched'],
                'search_time': search_results['search_time'],
                'cached': search_results['cached']
            }

            return Response(response_data, status=status.HTTP_200_OK)

        except Exception as e:
            return Response(
                {'error': 'Search failed', 'details': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class SearchQueryListView(APIView):
    """
    List all search queries
    """

    def get(self, request):
        """Get list of all search queries"""
        queries = SearchQuery.objects.all()
        serializer = SearchQuerySerializer(queries, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class SearchQueryDetailView(APIView):
    """
    Retrieve a specific search query
    """

    def get(self, request, pk):
        """Get a specific search query by ID"""
        try:
            query = SearchQuery.objects.get(pk=pk)
            serializer = SearchQuerySerializer(query)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except SearchQuery.DoesNotExist:
            return Response(
                {'error': 'Search query not found'},
                status=status.HTTP_404_NOT_FOUND
            )


class SearchQueryStoresView(APIView):
    """
    Get all stores for a specific search query
    """

    def get(self, request, pk):
        """Get stores associated with a search query"""
        try:
            query = SearchQuery.objects.get(pk=pk)
            stores = query.stores.all()
            serializer = StoreSerializer(stores, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except SearchQuery.DoesNotExist:
            return Response(
                {'error': 'Search query not found'},
                status=status.HTTP_404_NOT_FOUND
            )


class StoreListView(APIView):
    """
    List all stores with optional filtering
    """

    def get(self, request):
        """Get list of all stores with optional filters"""
        queryset = Store.objects.all()

        # Filter by search query
        query_id = request.query_params.get('query_id', None)
        if query_id:
            queryset = queryset.filter(search_query_id=query_id)

        # Filter by having product
        has_product = request.query_params.get('has_product', None)
        if has_product is not None:
            queryset = queryset.filter(
                has_product=has_product.lower() == 'true')

        # Filter by price range
        price_min = request.query_params.get('price_min', None)
        price_max = request.query_params.get('price_max', None)

        if price_min:
            queryset = queryset.filter(product_price__gte=price_min)
        if price_max:
            queryset = queryset.filter(product_price__lte=price_max)

        serializer = StoreDetailSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class StoreDetailView(APIView):
    """
    Retrieve a specific store
    """

    def get(self, request, pk):
        """Get a specific store by ID"""
        try:
            store = Store.objects.get(pk=pk)
            serializer = StoreDetailSerializer(store)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Store.DoesNotExist:
            return Response(
                {'error': 'Store not found'},
                status=status.HTTP_404_NOT_FOUND
            )
