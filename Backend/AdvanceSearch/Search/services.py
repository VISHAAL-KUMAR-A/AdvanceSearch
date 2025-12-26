import re
import json
import hashlib
from datetime import timedelta
from django.utils import timezone
from django.conf import settings
from apify_client import ApifyClient
import ollama


class NLPParser:
    def __init__(self, model_name="gemma3:4b"):
        self.model_name = model_name
        self.client = ollama

    def parse_natural_query(self, query):
        try:
            prompt = f"""Extract JSON from: "{query}"

Return JSON only:
{{"product_name": "main product/brand", "locations": ["location1", "location2"], "price_min": number or null,
    "price_max": number or null, "color": "color" or null, "category": "category" or null}}

Rules:
- Convert "10k"=10000, "50k"=50000
- Locations: Indian cities, areas, pincodes (all locations are in India)
- category lowercase (phones, perfumes, shoes)
- price_min/price_max: null if not specified
- If no location specified, return empty locations array []

Examples:
"phones in Mumbai" -> {{"product_name": "phones", "locations": ["Mumbai"], "price_min": null, "price_max": null, "color": null, "category": "phones"}}
"perfumes about 10k in Bangalore" -> {{"product_name": "perfumes", "locations": ["Bangalore"], "price_min": 10000, "price_max": 10000, "color": null, "category": "perfumes"}}
"shoes 10k to 20k" -> {{"product_name": "shoes", "locations": [], "price_min": 10000, "price_max": 20000, "color": null, "category": "shoes"}}

JSON:"""

            response = self.client.generate(
                model=self.model_name,
                prompt=prompt,
                options={
                    "temperature": 0.0,
                    "num_predict": 200,
                }
            )
            response_text = response.get('response', '')

            json_str = self._extract_json_from_response(response_text)

            if json_str:
                parsed = json.loads(json_str)
            else:
                parsed = self._fallback_parse(query)

            category = parsed.get('category')
            if category:
                category = str(category).lower()

            result = {
                'product_name': parsed.get('product_name', ''),
                'locations': parsed.get('locations', []),
                'filters': {
                    'price_min': parsed.get('price_min'),
                    'price_max': parsed.get('price_max'),
                    'color': parsed.get('color'),
                    'category': category
                },
                'raw_query': query
            }

            result['locations'] = [
                loc for loc in result['locations'] if loc and loc.strip()]

            if not result['product_name']:
                result['product_name'] = query.split(
                )[0] if query.split() else "Product"

            return result

        except Exception as e:
            print(f"⚠️ Error parsing query with Ollama: {str(e)}")
            return self._fallback_parse(query)

    def _extract_json_from_response(self, text):
        import re
        start_idx = text.find('{')
        if start_idx == -1:
            return None

        brace_count = 0
        end_idx = start_idx
        for i in range(start_idx, len(text)):
            if text[i] == '{':
                brace_count += 1
            elif text[i] == '}':
                brace_count -= 1
                if brace_count == 0:
                    end_idx = i
                    break

        if brace_count == 0 and end_idx > start_idx:
            json_str = text[start_idx:end_idx + 1]
            return json_str

        json_match = re.search(
            r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', text, re.DOTALL)
        if json_match:
            return json_match.group(0)

        return None

    def _fallback_parse(self, query):
        return {
            'product_name': query,
            'locations': [],
            'price_min': None,
            'price_max': None,
            'color': None,
            'category': None
        }

    def extract_with_ollama(self, text, extraction_type, context=""):
        try:
            prompts = {
                'price': f"""Extract price from: "{text}"
Return number only (convert 10k=10000, 25k=25000). If none, return "null".
Number:""",

                'color': f"""Extract color from: "{text}"
Return lowercase color name (black, white, red, blue, green, yellow, silver, gold, purple, pink, orange, brown, gray). If none, return "null".
Color:""",

                'product_name': f"""Extract product name/model from: "{text}"
Context: {context}
Return product name (e.g., "Samsung Galaxy S21", "iPhone 13 Pro") or "null".
Product:""",

                'instagram_username': f"""Convert to Instagram username: "{text}"
Rules: lowercase, underscores for spaces, no special chars, max 30 chars.
Username:""",

                'category_match': f"""Does this product match category "{context}"?
Product: "{text}"
Category: "{context}"
Return "yes" or "no" only.
Answer:"""
            }

            if extraction_type not in prompts:
                return None

            response = self.client.generate(
                model=self.model_name,
                prompt=prompts[extraction_type],
                options={
                    "temperature": 0.0,
                    "num_predict": 50,
                }
            )

            result = response.get('response', '').strip()
            result = result.replace('null', '').replace('None', '').strip()
            if not result or result.lower() in ['null', 'none', '']:
                return None

            return result

        except Exception as e:
            print(
                f"⚠️ Error extracting {extraction_type} with Ollama: {str(e)}")
            return None


class GoogleMapsService:
    def __init__(self):
        self.api_key = settings.APIFY_API_KEY
        self.client = ApifyClient(self.api_key) if self.api_key else None

    def search_stores(self, product_name, locations):
        if not self.client:
            raise ValueError("Apify API key not configured")

        all_stores = []

        # If no locations provided, default to India
        if not locations or len(locations) == 0:
            locations = ["India"]

        # Ensure all locations are in India - append "India" if not already present
        india_locations = []
        for location in locations:
            if location:
                location_lower = location.lower()
                # Check if location already mentions India
                if 'india' not in location_lower and 'indian' not in location_lower:
                    # Add India to ensure results are from India
                    india_locations.append(f"{location}, India")
                else:
                    india_locations.append(location)
            else:
                india_locations.append("India")

        for location in india_locations:
            try:
                query = f"{product_name} stores in {location}"
                print(f"Searching Google Maps via Apify: {query}")

                run_input = {
                    "searchStringsArray": [query],
                    "maxCrawledPlacesPerSearch": 10,
                    "language": "en",
                    "skipClosedPlaces": True,
                }

                run = self.client.actor(
                    "compass/crawler-google-places").call(run_input=run_input)

                items = self.client.dataset(
                    run["defaultDatasetId"]).list_items().items

                print(f"✅ Apify returned {len(items)} items")

                if items:
                    print(f"📋 Sample item keys: {list(items[0].keys())}")
                    print(
                        f"📋 Sample item: {json.dumps(items[0], indent=2, default=str)[:500]}")

                for item in items:
                    store_data = self._parse_apify_place(item)
                    if store_data:
                        all_stores.append(store_data)
                    else:
                        print(
                            f"⚠️ Failed to parse item: {item.get('title', 'No title')}")

            except Exception as e:
                location_str = location if location else "general"
                print(f"Error searching location {location_str}: {str(e)}")
                import traceback
                traceback.print_exc()
                continue

        return all_stores

    def _parse_apify_place(self, place):
        try:
            # Filter: Only include stores from India
            country_code = place.get('countryCode', '').upper()
            if country_code and country_code != 'IN':
                print(
                    f"⚠️ Skipping store from {country_code}: {place.get('title', 'Unknown')}")
                return None

            # Also check address for India
            address = (place.get('address') or place.get('fullAddress') or
                       place.get('location_address') or '')
            address_lower = address.lower()
            # If address doesn't contain India indicators, skip (unless countryCode is IN)
            if not country_code and address:
                india_indicators = ['india', 'indian', 'in ', 'bangalore', 'mumbai', 'delhi',
                                    'chennai', 'kolkata', 'hyderabad', 'pune', 'ahmedabad',
                                    'jaipur', 'surat', 'lucknow', 'kanpur', 'nagpur', 'indore',
                                    'thane', 'bhopal', 'visakhapatnam', 'patna', 'vadodara',
                                    'gurgaon', 'coimbatore', 'rajkot', 'kochi', 'ludhiana']
                if not any(indicator in address_lower for indicator in india_indicators):
                    print(
                        f"⚠️ Skipping store (likely not in India): {place.get('title', 'Unknown')} - {address[:50]}")
                    return None

            name = (place.get('title') or place.get('name') or
                    place.get('storeName') or '')

            phone = (place.get('phone') or place.get('phoneNumber') or
                     place.get('telephone') or '')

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
                'country_code': country_code or 'IN',  # Default to IN if not specified
            }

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
    def __init__(self):
        from apify_client import ApifyClient
        self.api_key = settings.APIFY_API_KEY
        self.client = ApifyClient(self.api_key)
        self.nlp_parser = NLPParser()  # Add NLP parser for Ollama-based extraction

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
                instagram_data = self._search_instagram(
                    store['name'], product_name)
                facebook_data = self._search_facebook(
                    store['name'], product_name
                )
                products = instagram_data.get(
                    'products', []) + facebook_data.get('products', [])

                print(f"📦 Found {len(products)} products at {store['name']}")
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
        try:
            if not self.client:
                return {'handle': None, 'products': []}

            print(f"🔍 Searching Instagram for: {store_name}")
            search_input = {
                "usernames": [self._generate_instagram_username(store_name)],
                "resultsLimit": 20,
            }

            try:
                max_retries = 3
                retry_delay = 2

                for attempt in range(max_retries):
                    try:
                        print(
                            f"   🔄 Attempt {attempt + 1}/{max_retries} to connect to Apify...")
                        run = self.client.actor("apify/instagram-profile-scraper").call(
                            run_input=search_input,
                            timeout_secs=90
                        )

                        items = self.client.dataset(
                            run["defaultDatasetId"]).list_items().items
                        print(f"   ✅ Successfully connected to Apify!")
                        break

                    except Exception as api_error:
                        error_msg = str(api_error)
                        print(
                            f"   ⚠️ Apify connection attempt {attempt + 1} failed: {error_msg[:200]}")

                        if attempt < max_retries - 1:
                            print(
                                f"   ⏳ Waiting {retry_delay} seconds before retry...")
                            import time
                            time.sleep(retry_delay)
                            retry_delay *= 2
                        else:
                            print(
                                f"   ❌ All {max_retries} attempts failed. Skipping this store.")
                            raise

                print(f"✅ Found {len(items)} Instagram posts")
                if items:
                    print(f"📊 First item keys: {list(items[0].keys())[:20]}")
                    sample_data = {k: str(v)[:100]
                                   for k, v in list(items[0].items())[:5]}
                    print(f"📊 Sample data: {sample_data}")

                products = []
                for profile_item in items:
                    if profile_item.get('error'):
                        print(
                            f"   ⚠️ Profile not found: {profile_item.get('username')}")
                        continue

                    latest_posts = profile_item.get('latestPosts', [])
                    print(
                        f"\n   📱 Found {len(latest_posts)} posts from @{profile_item.get('username')}")

                    for idx, post in enumerate(latest_posts):
                        print(
                            f"   Processing post {idx+1}/{len(latest_posts)}...")
                        product_info = self._extract_product_from_post(
                            post, product_name)
                        if product_info:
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
                return self._search_instagram_by_hashtag(store_name, product_name)

        except Exception as e:
            print(f"❌ Instagram search error: {str(e)}")
            return {'handle': None, 'products': []}

    def _generate_instagram_username(self, store_name):
        try:
            username = self.nlp_parser.extract_with_ollama(
                store_name,
                extraction_type='instagram_username'
            )
            if username:
                return username[:30]
            username = store_name.lower().replace(' ', '_').replace('-', '_')
            username = ''.join(c for c in username if c.isalnum() or c == '_')
            return username[:30]
        except Exception as e:
            print(f"⚠️ Error generating Instagram username: {str(e)}")
            username = store_name.lower().replace(' ', '_').replace('-', '_')
            username = ''.join(c for c in username if c.isalnum() or c == '_')
            return username[:30]

    def _search_instagram_by_hashtag(self, store_name, product_name):
        try:
            hashtag = f"{store_name.replace(' ', '').lower()}"
            print(f"🔍 Trying hashtag search: #{hashtag}")

            return {'handle': None, 'products': []}

        except Exception as e:
            print(f"❌ Hashtag search error: {str(e)}")
            return {'handle': None, 'products': []}

    def _extract_product_from_post(self, post, product_keyword):
        try:
            caption = post.get('caption', '') or ''

            print(
                f"      📝 Caption: {caption[:80]}{'...' if len(caption) > 80 else ''}")

            price = self._extract_price_from_text(caption)

            product_name = self._extract_product_name_from_caption(
                caption, product_keyword)

            color = self._extract_color_from_text(caption)

            if price:
                print(f"      💰 Found price: ₹{price}")
            if product_name:
                print(f"      📦 Found product: {product_name}")
            if color:
                print(f"      🎨 Found color: {color}")

            image_url = (
                post.get('displayUrl') or
                post.get('imageUrl') or
                post.get('image') or
                post.get('mediaUrl') or
                post.get('thumbnailUrl') or
                (post.get('images', {}) or {}).get('standard_resolution', {}).get(
                    'url') if isinstance(post.get('images'), dict) else None
            )

            post_url = (
                post.get('url') or
                post.get('link') or
                f"https://instagram.com/p/{post.get('shortCode', '')}" if post.get(
                    'shortCode') else None
            )

            if image_url:
                print(f"      🖼️ Image URL: {image_url[:80]}...")
            else:
                print(f"      ⚠️ No image URL found in post")
                print(f"      📋 Available keys: {list(post.keys())[:10]}")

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
        try:
            price_str = self.nlp_parser.extract_with_ollama(
                text,
                extraction_type='price'
            )

            if price_str:
                price_str = price_str.replace('₹', '').replace(
                    'Rs', '').replace('INR', '').strip()
                price_str = price_str.replace(',', '').replace(' ', '')

                if price_str.lower().endswith('k'):
                    price_str = price_str[:-1]
                    try:
                        price = float(price_str) * 1000
                        return price
                    except:
                        pass

                try:
                    price = float(price_str)
                    return price
                except:
                    pass

            return None
        except Exception as e:
            print(f"⚠️ Error extracting price with Ollama: {str(e)}")
            return None

    def _extract_color_from_text(self, text):
        try:
            color = self.nlp_parser.extract_with_ollama(
                text,
                extraction_type='color'
            )

            if color:
                return color.lower()

            return None
        except Exception as e:
            print(f"⚠️ Error extracting color with Ollama: {str(e)}")
            return None

    def _extract_product_name_from_caption(self, caption, product_keyword):
        try:
            product_name = self.nlp_parser.extract_with_ollama(
                caption,
                extraction_type='product_name',
                context=f"Looking for products related to: {product_keyword}"
            )

            if product_name:
                return product_name.strip()

            return None
        except Exception as e:
            print(f"⚠️ Error extracting product name with Ollama: {str(e)}")
            return None

    def _search_facebook(self, store_name, product_name):
        try:
            if not self.client:
                return {'page_url': None, 'products': []}

            print(f"🔍 Searching Facebook for: {store_name}")

            try:
                search_input = {
                    "searchQuery": store_name,
                    "maxPosts": 20,
                }

                # run = self.client.actor("apify/facebook-pages-scraper").call(
                #     run_input=search_input,
                #     timeout_secs=60
                # )
                # items = self.client.dataset(run["defaultDatasetId"]).list_items().items

                print(f"⚠️ Facebook scraping not fully implemented yet")
                return {'page_url': None, 'products': []}

            except Exception as e:
                print(f"⚠️ Facebook scraping failed: {str(e)}")
                return {'page_url': None, 'products': []}

        except Exception as e:
            print(f"❌ Facebook search error: {str(e)}")
            return {'page_url': None, 'products': []}


class SearchService:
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

        print("STEP 3: Filtering products by criteria...")
        filtered_products = self._filter_products(
            products,
            parsed_query['filters']
        )
        print(f"✅ {len(filtered_products)} products match your criteria\n")

        # Group products by store name (from product data)
        stores_with_products = {}
        for product in filtered_products:
            store_name = product.get('store_name', 'Unknown Store')
            if store_name not in stores_with_products:
                stores_with_products[store_name] = {
                    'products': [],
                    'instagram_handle': product.get('instagram_handle'),
                    'facebook_page': product.get('facebook_page'),
                }
            stores_with_products[store_name]['products'].append(product)

        # Create enriched stores list - include all stores, even without products
        # Match stores from Google Maps with products by name
        enriched_stores = []
        for store in stores:
            store_name = store.get('name', '')
            # Try to find matching products (case-insensitive, partial match)
            matched_products_key = None
            for product_store_name in stores_with_products.keys():
                if store_name.lower() == product_store_name.lower() or \
                   store_name.lower() in product_store_name.lower() or \
                   product_store_name.lower() in store_name.lower():
                    matched_products_key = product_store_name
                    break

            if matched_products_key:
                # Store has products - merge Google Maps data with product data
                product_data = stores_with_products[matched_products_key]
                enriched_stores.append({
                    'name': store.get('name', ''),
                    'address': store.get('address', '') or product_data['products'][0].get('store_address', ''),
                    'phone': store.get('phone_number', '') or product_data['products'][0].get('store_phone', ''),
                    'location': {
                        'latitude': store.get('latitude') or (product_data['products'][0].get('store_location', {}) or {}).get('latitude'),
                        'longitude': store.get('longitude') or (product_data['products'][0].get('store_location', {}) or {}).get('longitude')
                    },
                    'google_rating': store.get('google_rating'),
                    'google_reviews_count': store.get('google_reviews_count'),
                    'website': store.get('website', ''),
                    'instagram_handle': product_data.get('instagram_handle'),
                    'facebook_page': product_data.get('facebook_page'),
                    'products': product_data['products'],
                    'has_products': True,
                    'product_count': len(product_data['products'])
                })
            else:
                # Store found but no products extracted
                enriched_stores.append({
                    'name': store.get('name', ''),
                    'address': store.get('address', ''),
                    'phone': store.get('phone_number', ''),
                    'location': {
                        'latitude': store.get('latitude'),
                        'longitude': store.get('longitude')
                    },
                    'google_rating': store.get('google_rating'),
                    'google_reviews_count': store.get('google_reviews_count'),
                    'website': store.get('website', ''),
                    'products': [],
                    'has_products': False,
                    'product_count': 0
                })

        search_time = time.time() - start_time

        result = {
            'parsed_query': parsed_query,
            'products': filtered_products,
            'stores': enriched_stores,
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

        self._cache_result(query_hash, search_request_data, result)

        return result

    def _filter_products(self, products, filters):
        filtered = products

        if filters.get('price_min') or filters.get('price_max'):
            price_min = filters.get('price_min', 0)
            price_max = filters.get('price_max', float('inf'))

            print(
                f"   💰 Filtering by price: ₹{price_min:,.0f} - ₹{price_max:,.0f}")

            # More lenient: include products without prices, only filter those with prices
            filtered = [
                product for product in filtered
                # Include products without prices
                if not product.get('price') or
                # Or products within price range
                (price_min <= float(product['price']) <= price_max)
            ]
            print(
                f"   ✓ {len(filtered)} products in price range (including products without prices)")

        if filters.get('color'):
            color = filters.get('color').lower()
            print(f"   🎨 Filtering by color: {color}")

            filtered = [
                product for product in filtered
                if product.get('color') and
                color in product['color'].lower()
            ]
            print(f"   ✓ {len(filtered)} products match color")

        if filters.get('category'):
            category = filters.get('category').lower()
            print(
                f"   📱 Filtering by category: {category} (using Ollama semantic matching)")

            # Limit Ollama calls to avoid slowdown, but be more lenient
            products_to_check = filtered[:10] if len(
                filtered) > 10 else filtered
            remaining_products = filtered[10:] if len(filtered) > 10 else []

            matching_products = []

            # Check products with Ollama (first 10)
            for product in products_to_check:
                product_text = f"{product.get('name', '')} {product.get('description', '')}".strip(
                )
                store_name = product.get('store_name', '').lower()

                # If store name contains category, include product (stores are already filtered by category)
                if category in store_name:
                    matching_products.append(product)
                    continue

                if not product_text:
                    # If no text but from relevant store, include it
                    if category in store_name:
                        matching_products.append(product)
                    continue

                try:
                    match_result = self.nlp_parser.extract_with_ollama(
                        product_text,
                        extraction_type='category_match',
                        context=category
                    )

                    # If Ollama says yes, include it
                    if match_result and match_result.lower().strip() in ['yes', 'y', 'true', '1']:
                        matching_products.append(product)
                    # If Ollama fails or says no, do keyword fallback
                    elif not match_result or match_result.lower().strip() in ['no', 'n', 'false', '0']:
                        # More lenient keyword matching - check product text or store name
                        if (category in product_text.lower() or
                                any(word in product_text.lower() for word in category.split()) or
                                category in store_name):
                            matching_products.append(product)
                except Exception as e:
                    print(
                        f"   ⚠️ Error checking category match for {product.get('name', 'Unknown')}: {str(e)}")
                    # On error, include if keyword matches in product or store
                    if category in product_text.lower() or category in store_name:
                        matching_products.append(product)

            # For remaining products, use keyword matching (faster)
            for product in remaining_products:
                product_text = f"{product.get('name', '')} {product.get('description', '')}".strip(
                )
                store_name = product.get('store_name', '').lower()
                # Include if category matches in product text or store name
                if (category in product_text.lower() or
                    any(word in product_text.lower() for word in category.split()) or
                        category in store_name):
                    matching_products.append(product)

            filtered = matching_products
            print(f"   ✓ {len(filtered)} products match category")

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
