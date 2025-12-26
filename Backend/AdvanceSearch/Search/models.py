from django.db import models
from django.utils import timezone


class SearchQuery(models.Model):
    """Model to store user search queries"""
    product_name = models.CharField(max_length=255)
    product_description = models.TextField(blank=True, null=True)
    # price_min, price_max, category, etc.
    filters = models.JSONField(default=dict)
    locations = models.JSONField(default=list)  # list of location strings
    raw_query = models.TextField()  # original plain text query
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = 'Search Queries'

    def __str__(self):
        return f"{self.product_name} - {self.created_at.strftime('%Y-%m-%d %H:%M')}"


class Store(models.Model):
    """Model to store information about stores"""
    search_query = models.ForeignKey(
        SearchQuery, on_delete=models.CASCADE, related_name='stores')
    name = models.CharField(max_length=255)
    address = models.TextField()
    phone_number = models.CharField(max_length=50, blank=True, null=True)

    # Google Maps data
    google_place_id = models.CharField(
        max_length=255, blank=True, null=True, unique=True)
    latitude = models.DecimalField(
        max_digits=10, decimal_places=7, blank=True, null=True)
    longitude = models.DecimalField(
        max_digits=10, decimal_places=7, blank=True, null=True)
    google_rating = models.DecimalField(
        max_digits=3, decimal_places=2, blank=True, null=True)
    google_reviews_count = models.IntegerField(default=0)
    website = models.URLField(blank=True, null=True)

    # Social Media data
    instagram_handle = models.CharField(max_length=255, blank=True, null=True)
    facebook_page = models.CharField(max_length=255, blank=True, null=True)
    has_product = models.BooleanField(default=False)
    product_price = models.DecimalField(
        max_digits=10, decimal_places=2, blank=True, null=True)
    last_verified = models.DateTimeField(blank=True, null=True)
    # Recent posts mentioning the product
    social_media_posts = models.JSONField(default=list)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-google_rating', '-google_reviews_count']

    def __str__(self):
        return f"{self.name} - {self.address}"


class Product(models.Model):
    """Model to store product information found at stores"""
    store = models.ForeignKey(
        Store, on_delete=models.CASCADE, related_name='products')
    name = models.CharField(max_length=255)
    price = models.DecimalField(
        max_digits=10, decimal_places=2, blank=True, null=True)
    color = models.CharField(max_length=100, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    image_url = models.URLField(blank=True, null=True)
    post_url = models.URLField(blank=True, null=True)
    timestamp = models.DateTimeField(blank=True, null=True)
    username = models.CharField(max_length=255, blank=True, null=True)
    instagram_username = models.CharField(
        max_length=255, blank=True, null=True)
    likes_count = models.IntegerField(default=0)
    comments_count = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = 'Products'

    def __str__(self):
        return f"{self.name} - {self.store.name}"


class SearchResult(models.Model):
    """Model to cache search results"""
    query_hash = models.CharField(max_length=64, unique=True, db_index=True)
    query_data = models.JSONField()
    results = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Result for {self.query_hash}"

    def is_expired(self):
        return timezone.now() > self.expires_at
