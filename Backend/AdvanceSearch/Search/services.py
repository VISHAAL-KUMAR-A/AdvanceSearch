"""
Services for handling search operations
"""
import re
import json
import hashlib
from datetime import timedelta
from django.utils import timezone
from django.conf import settings


class NLPParser:
    """Parse natural language queries into structured data"""

    def __init__(self):
        self.price_patterns = [
            r'(\d+)k?\s*-?\s*to\s+(\d+)k?',  # 8k to 25k, 8k-25k
            r'(\d+)k?\s*-\s*(\d+)k?',  # 80k-90k, 80-90
            r'range\s+of\s+(\d+)k?\s*-?\s*to\s+(\d+)k?',  # range of 8k to 25k
            r'between\s+(\d+)k?\s*and\s+(\d+)k?',  # between 8k and 25k
            r'under\s+(\d+)k?',  # under 90k
            r'below\s+(\d+)k?',  # below 90k
            r'above\s+(\d+)k?',  # above 80k
            r'around\s+(\d+)k?',  # around 85k
            r'₹?\s*(\d+,?\d*)\s*-\s*₹?\s*(\d+,?\d*)',  # ₹80,000 - ₹90,000
        ]

        self.categories = [
            'electronics', 'mobile', 'phone', 'smartphone', 'phones',
            'laptop', 'computer', 'tablet', 'accessories',
            'clothing', 'fashion', 'apparel', 'shoes',
            'furniture', 'home', 'decor',
            'books', 'stationery',
            'grocery', 'food', 'restaurant'
        ]

        self.colors = [
            'black', 'white', 'red', 'blue', 'green', 'yellow',
            'silver', 'gold', 'rose gold', 'gray', 'grey',
            'purple', 'pink', 'orange', 'brown'
        ]

    def parse_natural_query(self, query):
        """
        Parse a complete natural language query into structured data

        Args:
            query: Natural language string like "I am searching for black color phones with a range of 8k to 25k in whitefield Bangalore"

        Returns:
            dict: {
                'product_name': str,
                'product_description': str,
                'filters': {
                    'price_min': float,
                    'price_max': float,
                    'category': str,
                    'color': str,
                },
                'locations': list[str],
                'raw_query': str
            }
        """
        query_lower = query.lower()

        result = {
            'product_name': '',
            'product_description': '',
            'filters': {},
            'locations': [],
            'raw_query': query
        }

        # Extract price range
        price_data = self._extract_price(query_lower)
        if price_data:
            result['filters'].update(price_data)

        # Extract category/product type
        category = self._extract_category(query_lower)
        if category:
            result['filters']['category'] = category
            result['product_name'] = category

        # Extract color
        color = self._extract_color(query_lower)
        if color:
            result['filters']['color'] = color
            result['product_description'] = f"{color} colored"

        # Extract location
        locations = self._extract_locations_from_query(query)
        if locations:
            result['locations'] = locations

        # Build product name if not set
        if not result['product_name']:
            result['product_name'] = self._guess_product_name(query_lower)

        return result

    def _extract_color(self, text):
        """Extract color from text"""
        for color in self.colors:
            if color in text:
                return color
        return None

    def _extract_locations_from_query(self, text):
        """Extract locations from natural language query"""
        # Look for location indicators
        location_indicators = [
            r'in\s+([a-zA-Z\s]+?)(?:\s+and\s+|$)',
            r'at\s+([a-zA-Z\s]+?)(?:\s+and\s+|$)',
            r'near\s+([a-zA-Z\s]+?)(?:\s+and\s+|$)',
            r'around\s+([a-zA-Z\s]+?)(?:\s+and\s+|$)',
        ]

        locations = []
        for pattern in location_indicators:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                location = match.group(1).strip()
                # Clean up the location
                # Remove trailing period
                location = re.sub(r'\s*\.$', '', location)
                if location and len(location) > 2:
                    locations.append(location)

        # If no locations found with indicators, try to find city names
        if not locations:
            # Common Indian cities
            cities = ['bangalore', 'delhi', 'mumbai', 'chennai', 'kolkata', 'hyderabad',
                      'pune', 'ahmedabad', 'jaipur', 'lucknow', 'whitefield', 'koramangala',
                      'indiranagar', 'jayanagar', 'btm', 'hsr', 'marathahalli']
            for city in cities:
                if city in text.lower():
                    # Try to get more context around the city name
                    pattern = rf'\b(\w+\s+)?{city}(\s+\w+)?\b'
                    match = re.search(pattern, text, re.IGNORECASE)
                    if match:
                        locations.append(match.group(0).strip())

        return list(set(locations)) if locations else []

    def _guess_product_name(self, text):
        """Try to guess product name from query"""
        # Look for common product indicators
        product_patterns = [
            r'searching for\s+(.+?)\s+(?:with|in|at|near)',
            r'looking for\s+(.+?)\s+(?:with|in|at|near)',
            r'want\s+(?:to buy\s+)?(.+?)\s+(?:with|in|at|near)',
            r'need\s+(.+?)\s+(?:with|in|at|near)',
        ]

        for pattern in product_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                product = match.group(1).strip()
                # Clean up common words
                product = re.sub(r'\b(a|an|the|some)\b', '',
                                 product, flags=re.IGNORECASE).strip()
                return product

        # Fallback: use category if found
        return self._extract_category(text) or 'product'

    def _extract_price(self, text):
        """Extract price range from text"""
        text = text.lower()

        # Try different price patterns
        for pattern in self.price_patterns:
            match = re.search(pattern, text)
            if match:
                groups = match.groups()

                if len(groups) == 2:
                    # Range pattern (e.g., 80k-90k)
                    min_val = self._normalize_price(groups[0])
                    max_val = self._normalize_price(groups[1])
                    return {'price_min': min_val, 'price_max': max_val}
                elif len(groups) == 1:
                    # Single value pattern
                    val = self._normalize_price(groups[0])
                    if 'under' in text or 'below' in text:
                        return {'price_max': val}
                    elif 'above' in text:
                        return {'price_min': val}
                    elif 'around' in text:
                        # +/- 10% range
                        return {
                            'price_min': val * 0.9,
                            'price_max': val * 1.1
                        }

        return {}

    def _normalize_price(self, price_str):
        """Convert price string to float (handles k suffix and commas)"""
        price_str = price_str.replace(',', '').strip()

        try:
            value = float(price_str)
            # If value is less than 1000, it's likely in thousands (k)
            if value < 1000:
                return value * 1000
            return value
        except:
            return 0

    def _extract_category(self, text):
        """Extract category from text"""
        text = text.lower()
        for category in self.categories:
            if category in text:
                return category
        return None

    def _extract_locations(self, text):
        """Extract locations from text"""
        # Split by common separators
        separators = [',', ';', '|', ' and ', ' & ']
        locations = [text]

        for sep in separators:
            new_locations = []
            for loc in locations:
                new_locations.extend([l.strip()
                                     for l in loc.split(sep) if l.strip()])
            locations = new_locations

        # Filter out empty strings and return unique locations
        return list(set([loc for loc in locations if loc]))


class GoogleMapsService:
    """Service for Google Maps search via Apify"""

    def __init__(self):
        from apify_client import ApifyClient
        self.api_key = settings.APIFY_API_KEY
        self.client = ApifyClient(self.api_key) if self.api_key else None

    def search_stores(self, product_name, locations):
        """
        Search for stores using Apify Google Maps scraper

        Args:
            product_name: Name of the product
            locations: List of location strings

        Returns:
            list: List of store dictionaries
        """
        if not self.client:
            raise ValueError("Apify API key not configured")

        all_stores = []

        for location in locations:
            try:
                # Search query: "{product_name} stores in {location}"
                query = f"{product_name} stores in {location}"

                print(f"Searching Google Maps via Apify: {query}")

                # Use Apify's Google Maps scraper
                # Actor: compass/crawler-google-places (one of the most popular)
                run_input = {
                    "searchStringsArray": [query],
                    "maxCrawledPlacesPerSearch": 10,  # Limit to 10 stores per location
                    "language": "en",
                    "skipClosedPlaces": True,
                }

                # Run the actor and wait for it to finish
                run = self.client.actor(
                    "compass/crawler-google-places").call(run_input=run_input)

                # Fetch results from the dataset
                items = self.client.dataset(
                    run["defaultDatasetId"]).list_items().items

                print(f"✅ Apify returned {len(items)} items")

                # Debug: Print first item structure if available
                if items:
                    print(f"📋 Sample item keys: {list(items[0].keys())}")
                    print(
                        f"📋 Sample item: {json.dumps(items[0], indent=2, default=str)[:500]}")

                # Parse each result
                for item in items:
                    store_data = self._parse_apify_place(item)
                    if store_data:
                        all_stores.append(store_data)
                    else:
                        print(
                            f"⚠️ Failed to parse item: {item.get('title', 'No title')}")

            except Exception as e:
                print(f"Error searching location {location}: {str(e)}")
                continue

        return all_stores

    def _parse_apify_place(self, place):
        """Parse Apify Google Maps place data"""
        try:
            # Handle multiple possible field name variations
            name = (place.get('title') or place.get('name') or
                    place.get('storeName') or '')

            address = (place.get('address') or place.get('fullAddress') or
                       place.get('location_address') or '')

            phone = (place.get('phone') or place.get('phoneNumber') or
                     place.get('telephone') or '')

            # Get location coordinates
            location = place.get('location', {})
            if isinstance(location, dict):
                lat = location.get('lat') or location.get('latitude')
                lng = location.get('lng') or location.get('longitude')
            else:
                lat = None
                lng = None

            store_data = {
                'name': name,
                'address': address,
                'phone_number': phone,
                'google_place_id': place.get('placeId', '') or place.get('place_id', ''),
                'latitude': lat,
                'longitude': lng,
                'google_rating': place.get('totalScore') or place.get('rating'),
                'google_reviews_count': place.get('reviewsCount', 0) or place.get('reviews', 0),
                'website': place.get('website', '') or place.get('url', ''),
            }

            # Only return if we have at least a name
            if store_data['name']:
                return store_data
            else:
                print(f"⚠️ Skipping place with no name: {place}")
                return None

        except Exception as e:
            print(f"❌ Error parsing place details: {str(e)}")
            print(f"   Place data: {place}")
            return None


class ApifyService:
    """Service for Apify API interactions (Instagram/Facebook scraping)"""

    def __init__(self):
        from apify_client import ApifyClient
        self.api_key = settings.APIFY_API_KEY
        self.client = ApifyClient(self.api_key)

    def enrich_stores_with_social_data(self, stores, product_name):
        """
        Enrich store data with Instagram/Facebook product listings

        Args:
            stores: List of store dictionaries from Google Maps
            product_name: Name of the product to search for

        Returns:
            list: Products found at these stores with store information
        """
        if not self.client:
            print(
                "⚠️ Warning: Apify API key not configured, skipping social media enrichment")
            return []

        all_products = []

        for store in stores:
            try:
                print(f"\n🏪 Processing store: {store['name']}")

                # Search Instagram for store products
                instagram_data = self._search_instagram(
                    store['name'], product_name)

                # Search Facebook for store products
                facebook_data = self._search_facebook(
                    store['name'], product_name)

                # Combine products from both sources
                products = instagram_data.get(
                    'products', []) + facebook_data.get('products', [])

                print(f"📦 Found {len(products)} products at {store['name']}")

                # Add store information to each product
                for product in products:
                    product.update({
                        'store_name': store['name'],
                        'store_address': store['address'],
                        'store_phone': store['phone_number'],
                        'store_location': {
                            'latitude': store['latitude'],
                            'longitude': store['longitude']
                        },
                        'instagram_handle': instagram_data.get('handle'),
                        'facebook_page': facebook_data.get('page_url'),
                    })
                    all_products.append(product)

            except Exception as e:
                print(f"❌ Error enriching store {store['name']}: {str(e)}")
                continue

        return all_products

    def _search_instagram(self, store_name, product_name):
        """Search Instagram for store and extract product listings"""
        try:
            if not self.client:
                return {'handle': None, 'products': []}

            print(f"🔍 Searching Instagram for: {store_name}")

            # Step 1: Search for the store's Instagram profile
            # Using apify/instagram-profile-scraper or similar
            search_input = {
                "usernames": [self._generate_instagram_username(store_name)],
                "resultsLimit": 20,  # Get recent 20 posts
            }

            try:
                # Use Instagram profile scraper with retry logic
                # Note: You may need to use different actors based on your Apify subscription
                max_retries = 3
                retry_delay = 2  # seconds

                for attempt in range(max_retries):
                    try:
                        print(
                            f"   🔄 Attempt {attempt + 1}/{max_retries} to connect to Apify...")
                        run = self.client.actor("apify/instagram-profile-scraper").call(
                            run_input=search_input,
                            timeout_secs=90  # Increased timeout
                        )

                        items = self.client.dataset(
                            run["defaultDatasetId"]).list_items().items
                        print(f"   ✅ Successfully connected to Apify!")
                        break  # Success, exit retry loop

                    except Exception as api_error:
                        error_msg = str(api_error)
                        print(
                            f"   ⚠️ Apify connection attempt {attempt + 1} failed: {error_msg[:200]}")

                        if attempt < max_retries - 1:
                            print(
                                f"   ⏳ Waiting {retry_delay} seconds before retry...")
                            import time
                            time.sleep(retry_delay)
                            retry_delay *= 2  # Exponential backoff
                        else:
                            print(
                                f"   ❌ All {max_retries} attempts failed. Skipping this store.")
                            raise  # Re-raise on final attempt

                print(f"✅ Found {len(items)} Instagram posts")

                # DEBUG: Show sample of what we got
                if items:
                    print(f"📊 First item keys: {list(items[0].keys())[:20]}")
                    sample_data = {k: str(v)[:100]
                                   for k, v in list(items[0].items())[:5]}
                    print(f"📊 Sample data: {sample_data}")

                # Extract products from posts
                products = []

                # The Instagram scraper returns PROFILE data, not posts
                # We need to extract actual posts from the 'latestPosts' field
                for profile_item in items:
                    # Check if this is an error response
                    if profile_item.get('error'):
                        print(
                            f"   ⚠️ Profile not found: {profile_item.get('username')}")
                        continue

                    # Extract posts from profile
                    latest_posts = profile_item.get('latestPosts', [])
                    print(
                        f"\n   📱 Found {len(latest_posts)} posts from @{profile_item.get('username')}")

                    for idx, post in enumerate(latest_posts):
                        print(
                            f"   Processing post {idx+1}/{len(latest_posts)}...")
                        product_info = self._extract_product_from_post(
                            post, product_name)
                        if product_info:
                            # Add store info to product
                            product_info['instagram_username'] = profile_item.get(
                                'username')
                            products.append(product_info)
                            print(
                                f"   ✅ Added post: {product_info.get('name', 'Unknown')}")

                return {
                    'handle': search_input["usernames"][0] if items else None,
                    'products': products
                }

            except Exception as e:
                print(f"⚠️ Instagram scraping failed: {str(e)}")
                # Fallback: Try hashtag search
                return self._search_instagram_by_hashtag(store_name, product_name)

        except Exception as e:
            print(f"❌ Instagram search error: {str(e)}")
            return {'handle': None, 'products': []}

    def _generate_instagram_username(self, store_name):
        """Generate likely Instagram username from store name"""
        # Remove special characters and spaces, convert to lowercase
        username = re.sub(r'[^a-zA-Z0-9_]', '',
                          store_name.lower().replace(' ', '_'))
        return username

    def _search_instagram_by_hashtag(self, store_name, product_name):
        """Search Instagram by hashtag as fallback"""
        try:
            hashtag = f"{store_name.replace(' ', '').lower()}"
            print(f"🔍 Trying hashtag search: #{hashtag}")

            # This would use apify/instagram-hashtag-scraper
            # For now, return empty
            return {'handle': None, 'products': []}

        except Exception as e:
            print(f"❌ Hashtag search error: {str(e)}")
            return {'handle': None, 'products': []}

    def _extract_product_from_post(self, post, product_keyword):
        """Extract product information from Instagram post"""
        try:
            # Get caption - Instagram posts have 'caption' field directly
            caption = post.get('caption', '') or ''

            # DEBUG MODE: Show post info
            print(
                f"      📝 Caption: {caption[:80]}{'...' if len(caption) > 80 else ''}")

            # Extract price from caption
            price = self._extract_price_from_text(caption)

            # Extract product name/model
            product_name = self._extract_product_name_from_caption(
                caption, product_keyword)

            # Extract color if mentioned
            color = self._extract_color_from_text(caption)

            # DEBUG: Show what we extracted
            if price:
                print(f"      💰 Found price: ₹{price}")
            if product_name:
                print(f"      📦 Found product: {product_name}")
            if color:
                print(f"      🎨 Found color: {color}")

            # Extract image URL - try multiple possible field names
            image_url = (
                post.get('displayUrl') or
                post.get('imageUrl') or
                post.get('image') or
                post.get('mediaUrl') or
                post.get('thumbnailUrl') or
                (post.get('images', {}) or {}).get('standard_resolution', {}).get(
                    'url') if isinstance(post.get('images'), dict) else None
            )

            # Extract post URL
            post_url = (
                post.get('url') or
                post.get('link') or
                f"https://instagram.com/p/{post.get('shortCode', '')}" if post.get(
                    'shortCode') else None
            )

            # DEBUG: Log image URL if found
            if image_url:
                print(f"      🖼️ Image URL: {image_url[:80]}...")
            else:
                print(f"      ⚠️ No image URL found in post")
                print(f"      📋 Available keys: {list(post.keys())[:10]}")

            # Return ALL posts for debugging (not filtering by keyword)
            return {
                'name': product_name or "Instagram Post",
                'price': price,
                'color': color,
                'description': caption[:300] if caption else "No caption available",
                'image_url': image_url,
                'post_url': post_url,
                'timestamp': post.get('timestamp'),
                'username': post.get('ownerUsername', 'Unknown')
            }

        except Exception as e:
            print(f"⚠️ Error extracting product from post: {str(e)}")
            print(f"   Post structure: {post}")
            return None

    def _extract_price_from_text(self, text):
        """Extract price from text (captions, posts)"""
        # Price patterns for Indian market
        patterns = [
            r'₹\s*(\d+,?\d*)',  # ₹25,000 or ₹25000
            r'Rs\.?\s*(\d+,?\d*)',  # Rs. 25000 or Rs 25000
            r'INR\s*(\d+,?\d*)',  # INR 25000
            r'Price:?\s*₹?\s*(\d+,?\d*)',  # Price: ₹25000
            r'@\s*₹?\s*(\d+,?\d*)k?',  # @ ₹25k or @ 25000
        ]

        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                price_str = match.group(1).replace(',', '')
                try:
                    price = float(price_str)
                    # If ends with 'k' in original text, multiply by 1000
                    if 'k' in match.group(0).lower():
                        price *= 1000
                    return price
                except:
                    continue

        return None

    def _extract_color_from_text(self, text):
        """Extract color from text"""
        colors = [
            'black', 'white', 'red', 'blue', 'green', 'yellow',
            'silver', 'gold', 'rose gold', 'gray', 'grey',
            'purple', 'pink', 'orange', 'brown', 'cosmic gray',
            'phantom black', 'cloud white'
        ]

        text_lower = text.lower()
        for color in colors:
            if color in text_lower:
                return color

        return None

    def _extract_product_name_from_caption(self, caption, product_keyword):
        """Extract specific product name/model from caption"""
        # Look for patterns like "Samsung Galaxy S21", "iPhone 13 Pro", etc.
        patterns = [
            r'(Samsung\s+Galaxy\s+[A-Z0-9\s]+)',
            r'(Galaxy\s+[A-Z0-9\s]+)',
            r'(iPhone\s+\d+\s*[A-Za-z]*)',
            r'([A-Z][a-z]+\s+[A-Z0-9]+(?:\s+[A-Z0-9]+)?)',  # Generic brand model
        ]

        for pattern in patterns:
            match = re.search(pattern, caption, re.IGNORECASE)
            if match:
                return match.group(1).strip()

        return None

    def _search_facebook(self, store_name, product_name):
        """Search Facebook for store and extract product listings"""
        try:
            if not self.client:
                return {'page_url': None, 'products': []}

            print(f"🔍 Searching Facebook for: {store_name}")

            # Facebook scraping with Apify
            # Note: Facebook scraping is more restricted and may require specific actors
            # Common actors: apify/facebook-pages-scraper, apify/facebook-posts-scraper

            try:
                # Search for Facebook page
                search_input = {
                    "searchQuery": store_name,
                    "maxPosts": 20,
                }

                # This would use a Facebook scraper actor
                # run = self.client.actor("apify/facebook-pages-scraper").call(
                #     run_input=search_input,
                #     timeout_secs=60
                # )
                # items = self.client.dataset(run["defaultDatasetId"]).list_items().items

                # For now, return empty as Facebook scraping needs specific setup
                print(f"⚠️ Facebook scraping not fully implemented yet")
                return {'page_url': None, 'products': []}

            except Exception as e:
                print(f"⚠️ Facebook scraping failed: {str(e)}")
                return {'page_url': None, 'products': []}

        except Exception as e:
            print(f"❌ Facebook search error: {str(e)}")
            return {'page_url': None, 'products': []}


class SearchService:
    """Main search service that orchestrates all components"""

    def __init__(self):
        self.nlp_parser = NLPParser()
        self.maps_service = GoogleMapsService()
        self.apify_service = ApifyService()

    def search(self, search_request_data):
        """
        Main search method - finds products at stores based on query

        Args:
            search_request_data: Validated data from SearchRequestSerializer

        Returns:
            dict: Search results with products
        """
        import time
        start_time = time.time()

        # Check cache first (but allow bypass via query param)
        query_hash = self._generate_query_hash(search_request_data)
        bypass_cache = search_request_data.get('bypass_cache', False)

        if not bypass_cache:
            cached_result = self._get_cached_result(query_hash)
            if cached_result:
                print(
                    f"📦 Returning cached result (use bypass_cache=True to force fresh search)")
                cached_result['cached'] = True
                cached_result['search_time'] = time.time() - start_time
                return cached_result

        # Parse natural language query
        query = search_request_data.get('query', '')
        parsed_query = self.nlp_parser.parse_natural_query(query)

        print(f"\n{'='*60}")
        print(f"🔍 SEARCH PIPELINE STARTED")
        print(f"{'='*60}")
        print(f"📝 Query: {query}")
        print(f"📦 Product: {parsed_query['product_name']}")
        print(f"🎨 Filters: {parsed_query['filters']}")
        print(f"📍 Locations: {parsed_query['locations']}")
        print(f"{'='*60}\n")

        # Step 1: Search Google Maps for stores
        print("STEP 1: Finding stores on Google Maps...")
        try:
            stores = self.maps_service.search_stores(
                product_name=parsed_query['product_name'],
                locations=parsed_query['locations']
            )
            print(f"✅ Found {len(stores)} stores\n")
        except Exception as e:
            print(f"❌ ERROR in Step 1 (Google Maps): {str(e)}")
            import traceback
            traceback.print_exc()
            stores = []
            print(f"⚠️ Continuing with 0 stores...\n")

        # Step 2: Extract products from stores' social media
        print("STEP 2: Extracting products from stores' Instagram/Facebook...")
        try:
            products = self.apify_service.enrich_stores_with_social_data(
                stores=stores,
                product_name=parsed_query['product_name']
            )
            print(f"✅ Found {len(products)} products across all stores\n")
        except Exception as e:
            print(f"❌ ERROR in Step 2 (Instagram/Facebook): {str(e)}")
            import traceback
            traceback.print_exc()
            products = []
            print(f"⚠️ Continuing with 0 products...\n")

        # Step 3: Filter products by criteria
        print("STEP 3: Filtering products by criteria...")
        filtered_products = self._filter_products(
            products,
            parsed_query['filters']
        )
        print(f"✅ {len(filtered_products)} products match your criteria\n")

        search_time = time.time() - start_time

        result = {
            'parsed_query': parsed_query,
            'products': filtered_products,
            'total_products': len(filtered_products),
            'total_stores_searched': len(stores),
            'search_time': search_time,
            'cached': False
        }

        print(f"{'='*60}")
        print(f"✅ SEARCH COMPLETED in {search_time:.2f}s")
        print(
            f"📊 Results: {len(filtered_products)} products from {len(stores)} stores")
        print(f"{'='*60}\n")

        # Cache the result
        self._cache_result(query_hash, search_request_data, result)

        return result

    def _filter_products(self, products, filters):
        """Filter products based on user criteria (price, color, etc.)"""
        filtered = products

        # Filter by price range
        if filters.get('price_min') or filters.get('price_max'):
            price_min = filters.get('price_min', 0)
            price_max = filters.get('price_max', float('inf'))

            print(
                f"   💰 Filtering by price: ₹{price_min:,.0f} - ₹{price_max:,.0f}")

            filtered = [
                product for product in filtered
                if product.get('price') and
                price_min <= float(product['price']) <= price_max
            ]
            print(f"   ✓ {len(filtered)} products in price range")

        # Filter by color
        if filters.get('color'):
            color = filters.get('color').lower()
            print(f"   🎨 Filtering by color: {color}")

            filtered = [
                product for product in filtered
                if product.get('color') and
                color in product['color'].lower()
            ]
            print(f"   ✓ {len(filtered)} products match color")

        # Filter by category if needed
        if filters.get('category'):
            category = filters.get('category').lower()
            print(f"   📱 Filtering by category: {category}")

            filtered = [
                product for product in filtered
                if category in product.get('name', '').lower() or
                category in product.get('description', '').lower()
            ]
            print(f"   ✓ {len(filtered)} products in category")

        return filtered

    def _generate_query_hash(self, query_data):
        """Generate a hash for the query for caching"""
        query_str = json.dumps(query_data, sort_keys=True)
        return hashlib.sha256(query_str.encode()).hexdigest()

    def _get_cached_result(self, query_hash):
        """Get cached result if available and not expired"""
        from .models import SearchResult

        try:
            cached = SearchResult.objects.get(query_hash=query_hash)
            if not cached.is_expired():
                return cached.results
        except SearchResult.DoesNotExist:
            pass

        return None

    def _cache_result(self, query_hash, query_data, result):
        """Cache search result"""
        from .models import SearchResult

        try:
            expires_at = timezone.now() + timedelta(hours=24)

            SearchResult.objects.update_or_create(
                query_hash=query_hash,
                defaults={
                    'query_data': query_data,
                    'results': result,
                    'expires_at': expires_at
                }
            )
        except Exception as e:
            print(f"Error caching result: {str(e)}")
