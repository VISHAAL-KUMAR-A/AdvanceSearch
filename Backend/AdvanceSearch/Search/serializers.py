from rest_framework import serializers
from .models import SearchQuery, Store, SearchResult, Product


class StoreSerializer(serializers.ModelSerializer):
    """Serializer for Store model"""

    class Meta:
        model = Store
        fields = [
            'id', 'name', 'address', 'phone_number',
            'google_place_id', 'latitude', 'longitude',
            'google_rating', 'google_reviews_count', 'website',
            'instagram_handle', 'facebook_page',
            'has_product', 'product_price', 'last_verified',
            'social_media_posts', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class SearchQuerySerializer(serializers.ModelSerializer):
    """Serializer for SearchQuery model"""
    stores = StoreSerializer(many=True, read_only=True)

    class Meta:
        model = SearchQuery
        fields = [
            'id', 'product_name', 'product_description',
            'filters', 'locations', 'raw_query',
            'stores', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class SearchRequestSerializer(serializers.Serializer):
    """Serializer for incoming search requests"""
    query = serializers.CharField(
        help_text="Natural language query like 'I am searching for black color phones with a range of 8k to 25k in whitefield Bangalore'"
    )
    bypass_cache = serializers.BooleanField(
        required=False,
        default=False,
        help_text="Set to True to force a fresh search and bypass cache"
    )

    def validate(self, data):
        """Custom validation"""
        if not data.get('query') or not data.get('query').strip():
            raise serializers.ValidationError({
                'query': 'Search query is required'
            })

        return data


class ProductSerializer(serializers.ModelSerializer):
    """Serializer for Product model"""
    # Store information from related Store model
    store_name = serializers.CharField(source='store.name', read_only=True)
    store_address = serializers.CharField(
        source='store.address', read_only=True)
    store_phone = serializers.CharField(
        source='store.phone_number', read_only=True)
    store_location = serializers.SerializerMethodField()
    instagram_handle = serializers.CharField(
        source='store.instagram_handle', read_only=True)
    facebook_page = serializers.CharField(
        source='store.facebook_page', read_only=True)

    class Meta:
        model = Product
        fields = [
            'id', 'name', 'price', 'color', 'description',
            'image_url', 'post_url', 'timestamp', 'username',
            'instagram_username', 'likes_count', 'comments_count',
            'store_name', 'store_address', 'store_phone',
            'store_location', 'instagram_handle', 'facebook_page',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_store_location(self, obj):
        """Get store location as dict"""
        if obj.store.latitude and obj.store.longitude:
            return {
                'latitude': float(obj.store.latitude),
                'longitude': float(obj.store.longitude)
            }
        return None


class SearchResponseSerializer(serializers.Serializer):
    """Serializer for search results response - references SearchQuery and Product models"""
    query_id = serializers.IntegerField(read_only=True)
    product_name = serializers.CharField(read_only=True)
    filters_applied = serializers.DictField(read_only=True)
    locations_searched = serializers.ListField(
        child=serializers.CharField(), read_only=True)
    products_found = ProductSerializer(many=True, read_only=True)
    total_products = serializers.IntegerField(read_only=True)
    total_stores_searched = serializers.IntegerField(read_only=True)
    search_time = serializers.FloatField(
        help_text="Search time in seconds", read_only=True)
    cached = serializers.BooleanField(default=False, read_only=True)


class StoreDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for individual store"""

    class Meta:
        model = Store
        fields = '__all__'
