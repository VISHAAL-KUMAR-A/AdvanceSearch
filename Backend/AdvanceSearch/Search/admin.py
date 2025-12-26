from django.contrib import admin
from .models import SearchQuery, Store, SearchResult


@admin.register(SearchQuery)
class SearchQueryAdmin(admin.ModelAdmin):
    list_display = ['product_name', 'created_at',
                    'get_locations', 'get_filters']
    list_filter = ['created_at']
    search_fields = ['product_name', 'raw_query']
    readonly_fields = ['created_at', 'updated_at']

    def get_locations(self, obj):
        return ', '.join(obj.locations) if obj.locations else '-'
    get_locations.short_description = 'Locations'

    def get_filters(self, obj):
        return str(obj.filters) if obj.filters else '-'
    get_filters.short_description = 'Filters'


@admin.register(Store)
class StoreAdmin(admin.ModelAdmin):
    list_display = [
        'name', 'phone_number', 'has_product',
        'product_price', 'google_rating', 'created_at'
    ]
    list_filter = ['has_product', 'created_at', 'google_rating']
    search_fields = ['name', 'address', 'phone_number']
    readonly_fields = ['created_at', 'updated_at', 'google_place_id']

    fieldsets = (
        ('Basic Information', {
            'fields': ('search_query', 'name', 'address', 'phone_number')
        }),
        ('Google Maps Data', {
            'fields': (
                'google_place_id', 'latitude', 'longitude',
                'google_rating', 'google_reviews_count', 'website'
            )
        }),
        ('Social Media Data', {
            'fields': (
                'instagram_handle', 'facebook_page', 'has_product',
                'product_price', 'last_verified', 'social_media_posts'
            )
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at')
        }),
    )


@admin.register(SearchResult)
class SearchResultAdmin(admin.ModelAdmin):
    list_display = ['query_hash', 'created_at', 'expires_at', 'is_expired']
    list_filter = ['created_at', 'expires_at']
    search_fields = ['query_hash']
    readonly_fields = ['created_at']
