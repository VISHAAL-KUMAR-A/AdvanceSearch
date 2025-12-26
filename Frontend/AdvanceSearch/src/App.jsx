import { useState } from 'react'
import axios from 'axios'
import './App.css'

// API Configuration
const API_BASE_URL = 'http://localhost:8000/api'

function App() {
  const [searchQuery, setSearchQuery] = useState('')
  const [loading, setLoading] = useState(false)
  const [results, setResults] = useState(null)
  const [error, setError] = useState(null)
  const [bypassCache, setBypassCache] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    
    if (!searchQuery.trim()) {
      setError('Please enter a search query')
      return
    }
    
    setLoading(true)
    setError(null)
    setResults(null)

    try {
      const response = await axios.post(`${API_BASE_URL}/search/`, {
        query: searchQuery,
        bypass_cache: bypassCache
      })
      setResults(response.data)
    } catch (err) {
      setError(err.response?.data?.error || 'An error occurred while searching')
      console.error('Search error:', err)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="app">
      <header className="app-header">
        <h1>🔍 Advanced Store Search</h1>
        <p>Find stores with products you're looking for</p>
      </header>

      <div className="container">
        <form className="search-form" onSubmit={handleSubmit}>
          <div className="form-group">
            <label htmlFor="searchQuery">What are you looking for?</label>
            <textarea
              id="searchQuery"
              name="searchQuery"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="e.g., I am searching for black color phones with a range of 8k to 25k in whitefield Bangalore"
              rows="3"
              required
            />
            <small>Describe what you're looking for in natural language - include product, price range, color, and location</small>
          </div>

          <div className="form-group" style={{ marginBottom: '1rem' }}>
            <label style={{ 
              display: 'flex', 
              alignItems: 'center', 
              gap: '0.5rem',
              cursor: 'pointer',
              fontSize: '0.9rem'
            }}>
              <input
                type="checkbox"
                checked={bypassCache}
                onChange={(e) => setBypassCache(e.target.checked)}
                style={{ cursor: 'pointer' }}
              />
              <span>🔄 Force fresh search (bypass cache)</span>
            </label>
            <small style={{ display: 'block', marginTop: '0.25rem', color: 'var(--text-muted)' }}>
              Check this to get fresh results from Apify instead of cached data
            </small>
          </div>

          <button type="submit" className="btn btn-primary btn-block" disabled={loading}>
            {loading ? (
              <>
                <span className="spinner"></span>
                Searching...
              </>
            ) : (
              <>
                🔍 Search Stores
              </>
            )}
          </button>
        </form>

        {error && (
          <div className="error-message">
            <strong>Error:</strong> {error}
          </div>
        )}

        {results && (
          <div className="results-section">
            <div className="results-header">
              <div className="results-info">
                <h2>Search Results</h2>
                <div className="results-meta">
                  <span>
                    📦 <strong>{results.product_name}</strong>
                  </span>
                  <span>
                    🛍️ <strong>{results.total_products}</strong> products found
                  </span>
                  <span>
                    🏪 <strong>{results.total_stores_searched}</strong> stores searched
                  </span>
                  <span>
                    ⏱️ {results.search_time.toFixed(2)}s
                  </span>
                  {results.cached ? (
                    <span className="badge badge-success" title="These results were loaded from cache. Check 'Force fresh search' to get new results.">
                      ⚡ Cached
                    </span>
                  ) : (
                    <span className="badge" style={{ background: 'var(--primary)', color: 'white' }} title="Fresh results from Apify">
                      🔄 Fresh
                    </span>
                  )}
                </div>
              </div>
            </div>

            {results.total_products === 0 ? (
              <div className="empty-state">
                <svg fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9.172 16.172a4 4 0 015.656 0M9 10h.01M15 10h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
                <h3>No products found</h3>
                <p>Try adjusting your search criteria or disable test mode to search real Instagram data</p>
              </div>
            ) : (
              <div className="stores-grid">
                {results.products_found.map((product, idx) => (
                  <ProductCard key={idx} product={product} />
                ))}
              </div>
            )}
          </div>
        )}

        {!results && !loading && (
          <div className="empty-state">
            <svg fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
            </svg>
            <h3>Start Your Search</h3>
            <p>Enter product details and location to find stores</p>
          </div>
        )}
      </div>
    </div>
  )
}

function ProductCard({ product }) {
  const [imageError, setImageError] = useState(false);
  
  return (
    <div className="store-card">
      {/* Product Image */}
      {product.image_url && (
        <div style={{ 
          width: '100%', 
          height: '300px', 
          borderRadius: '8px 8px 0 0',
          marginBottom: '1rem',
          overflow: 'hidden',
          backgroundColor: '#f0f0f0',
          position: 'relative'
        }}>
          {!imageError ? (
            <img 
              src={product.image_url} 
              alt={product.name || 'Instagram post'}
              style={{
                width: '100%',
                height: '100%',
                objectFit: 'cover',
                cursor: product.post_url ? 'pointer' : 'default',
                transition: 'transform 0.2s ease'
              }}
              onClick={() => {
                if (product.post_url) {
                  window.open(product.post_url, '_blank', 'noopener,noreferrer');
                }
              }}
              onMouseEnter={(e) => {
                if (product.post_url) {
                  e.target.style.transform = 'scale(1.02)';
                }
              }}
              onMouseLeave={(e) => {
                e.target.style.transform = 'scale(1)';
              }}
              onError={() => {
                setImageError(true);
              }}
            />
          ) : (
            <div style={{
              width: '100%',
              height: '100%',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
              color: 'white',
              fontSize: '3rem',
              cursor: product.post_url ? 'pointer' : 'default'
            }}
            onClick={() => {
              if (product.post_url) {
                window.open(product.post_url, '_blank', 'noopener,noreferrer');
              }
            }}>
              📱
            </div>
          )}
        </div>
      )}

      <div className="store-header">
        <div>
          <h3 className="store-name">{product.name}</h3>
          {product.color && (
            <div style={{ marginTop: '0.5rem' }}>
              <span style={{ 
                background: 'var(--primary)', 
                color: 'white', 
                padding: '2px 8px', 
                borderRadius: '4px',
                fontSize: '0.85rem'
              }}>
                🎨 {product.color}
              </span>
            </div>
          )}
        </div>
      </div>

      {/* Product Price */}
      {product.price && (
        <div style={{ 
          fontSize: '1.5rem', 
          fontWeight: 'bold', 
          color: 'var(--success)',
          margin: '1rem 0'
        }}>
          ₹{parseFloat(product.price).toLocaleString('en-IN')}
        </div>
      )}

      {/* Engagement Metrics */}
      {(product.likes_count > 0 || product.comments_count > 0) && (
        <div style={{
          display: 'flex',
          gap: '1rem',
          marginBottom: '1rem',
          fontSize: '0.9rem',
          color: 'var(--text-muted)'
        }}>
          {product.likes_count > 0 && (
            <span>❤️ {product.likes_count.toLocaleString()} likes</span>
          )}
          {product.comments_count > 0 && (
            <span>💬 {product.comments_count.toLocaleString()} comments</span>
          )}
        </div>
      )}

      {/* Product Description */}
      {product.description && (
        <p style={{ 
          color: 'var(--text-muted)', 
          fontSize: '0.9rem',
          lineHeight: '1.4',
          marginBottom: '1rem'
        }}>
          {product.description.substring(0, 150)}
          {product.description.length > 150 ? '...' : ''}
        </p>
      )}

      {/* Store Information */}
      <div className="store-info" style={{ 
        borderTop: '1px solid var(--border)', 
        paddingTop: '1rem',
        marginTop: '1rem'
      }}>
        <div style={{ fontWeight: 'bold', marginBottom: '0.5rem' }}>
          🏪 Available at:
        </div>
        
        <div className="store-info-item">
          <span className="store-info-icon">🏬</span>
          <span style={{ fontWeight: '500' }}>{product.store_name}</span>
        </div>

        {product.store_address && (
          <div className="store-info-item">
            <span className="store-info-icon">📍</span>
            <span>{product.store_address}</span>
          </div>
        )}
        
        {product.store_phone && (
          <div className="store-info-item">
            <span className="store-info-icon">📞</span>
            <span>{product.store_phone}</span>
          </div>
        )}
      </div>

      {/* Social Media Links */}
      {(product.instagram_handle || product.facebook_page || product.post_url) && (
        <div className="social-links" style={{ marginTop: '1rem' }}>
          {product.instagram_handle && (
            <a 
              href={`https://instagram.com/${product.instagram_handle.replace('@', '')}`}
              target="_blank"
              rel="noopener noreferrer"
              className="social-link"
            >
              📷 Instagram
            </a>
          )}
          {product.facebook_page && (
            <a 
              href={product.facebook_page}
              target="_blank"
              rel="noopener noreferrer"
              className="social-link"
            >
              👍 Facebook
            </a>
          )}
          {product.post_url && (
            <a 
              href={product.post_url}
              target="_blank"
              rel="noopener noreferrer"
              className="social-link"
              style={{ background: 'var(--accent-light)' }}
            >
              🔗 View Post
            </a>
          )}
        </div>
      )}

      {/* Instagram Username & Timestamp */}
      <div style={{ 
        marginTop: '1rem', 
        paddingTop: '1rem',
        borderTop: '1px solid var(--border)',
        fontSize: '0.85rem',
        color: 'var(--text-muted)'
      }}>
        {(product.instagram_username || product.username) && (
          <div>
            📷 @{product.instagram_username || product.username}
            {product.post_url && (
              <a 
                href={product.post_url} 
                target="_blank" 
                rel="noopener noreferrer"
                style={{ 
                  marginLeft: '0.5rem', 
                  color: 'var(--primary)',
                  textDecoration: 'none'
                }}
              >
                View on Instagram →
              </a>
            )}
          </div>
        )}
        {product.timestamp && (
          <div style={{ marginTop: '0.25rem' }}>
            📅 {new Date(product.timestamp).toLocaleDateString()}
          </div>
        )}
      </div>
    </div>
  )
}

export default App
