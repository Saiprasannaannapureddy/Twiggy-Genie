
import { useEffect, useState } from 'react'
import './App.css'

const API = import.meta.env.VITE_API_URL || '/api'

async function request(path, options = {}, token = '') {
  const headers = {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...options.headers,
  }

  const response = await fetch(`${API}${path}`, {
    ...options,
    headers,
  })

  const data = await response.json().catch(() => ({}))

  if (!response.ok) {
    throw new Error(data.detail || data.message || 'Something went wrong')
  }

  return data
}

function getArray(data) {
  if (Array.isArray(data)) return data

  if (data && typeof data === 'object') {
    for (const key of [
      'restaurants',
      'dishes',
      'items',
      'results',
      'data',
      'menu',
    ]) {
      if (Array.isArray(data[key])) return data[key]
    }
  }

  return []
}

function App() {
  const [token, setToken] = useState('')
  const [userId, setUserId] = useState('')
  const [page, setPage] = useState('home')
  const [authMode, setAuthMode] = useState('login')

  const [form, setForm] = useState({
    name: '',
    email: '',
    password: '',
    address: '',
    diet: 'non-veg',
    default_budget: 1000,
  })

  const [profile, setProfile] = useState({
    address: '',
    diet: 'non-veg',
    allergens: [],
    default_budget: 1000,
  })

  const [profileAllergens, setProfileAllergens] = useState('')

  const [restaurants, setRestaurants] = useState([])
  const [dishes, setDishes] = useState([])
  const [cart, setCart] = useState([])
  const [selectedRestaurant, setSelectedRestaurant] = useState(null)
  const [city, setCity] = useState('Hyderabad')
  const [search, setSearch] = useState('')

  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      text: 'Hello! I am Twiggy Genie. Tell me what you would like to eat today. 🍽️',
    },
  ])

  const [chatInput, setChatInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [confirmation, setConfirmation] = useState(null)

  const [filters, setFilters] = useState({
    veg_type: '',
    max_price: '',
    jain_friendly: false,
  })

  const [orderId, setOrderId] = useState('')
  const [orderStatus, setOrderStatus] = useState(null)
  const [orders, setOrders] = useState([])

  const isLoggedIn = Boolean(token && userId)

  useEffect(() => {
    loadRestaurants()
  }, [city])

  async function loadRestaurants() {
    try {
      const data = await request(
        `/restaurants/?city=${encodeURIComponent(city)}`
      )
      setRestaurants(getArray(data))
    } catch (err) {
      setError(err.message)
    }
  }

  async function loadMenu(restaurant) {
    setSelectedRestaurant(restaurant)
    setLoading(true)
    setError('')
    setPage('menu')

    try {
      const id = restaurant.restaurant_id || restaurant.id

      const data = await request(
        `/restaurants/${encodeURIComponent(id)}/menu`
      )

      setDishes(getArray(data))
    } catch (err) {
      setError(err.message)
      setDishes([])
    } finally {
      setLoading(false)
    }
  }

  async function searchDishes(event) {
    event?.preventDefault()
    setLoading(true)
    setError('')
    setPage('search')

    try {
      const params = new URLSearchParams()

      if (search.trim()) params.set('name', search.trim())

      params.set('city', city)

      if (filters.veg_type) {
        params.set('veg_type', filters.veg_type)
      }

      if (filters.max_price) {
        params.set('max_price', filters.max_price)
      }

      if (filters.jain_friendly) {
        params.set('jain_friendly', 'true')
      }

      const data = await request(`/search/dishes?${params.toString()}`)
      setDishes(getArray(data))
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  async function authenticate(event) {
    event.preventDefault()
    setLoading(true)
    setError('')
    setNotice('')

    try {
      if (authMode === 'signup') {
        await request('/auth/signup', {
          method: 'POST',
          body: JSON.stringify({
            ...form,
            default_budget: Number(form.default_budget),
            allergens: [],
          }),
        })
      }

      const data = await request('/auth/login', {
        method: 'POST',
        body: JSON.stringify({
          email: form.email,
          password: form.password,
        }),
      })

      if (!data.access_token || !data.user_id) {
        throw new Error(
          'Login response did not contain an access token and user ID.'
        )
      }

      setToken(data.access_token)
      setUserId(data.user_id)
      setPage('home')
      setNotice('Welcome to Twiggy Genie! 🎉')
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  function logout() {
    setToken('')
    setUserId('')
    setCart([])
    setOrders([])
    setOrderId('')
    setOrderStatus(null)
    setPage('home')
    setNotice('You have been logged out.')
  }

  async function loadProfile() {
    if (!isLoggedIn) {
      setPage('auth')
      return
    }

    setLoading(true)
    setError('')

    try {
      const data = await request(
        `/auth/profile/${encodeURIComponent(userId)}`,
        {},
        token
      )

      const nextProfile = {
        address: data.address || '',
        diet: data.diet || 'non-veg',
        allergens: Array.isArray(data.allergens)
          ? data.allergens
          : [],
        default_budget: data.default_budget ?? 1000,
      }

      setProfile(nextProfile)
      setProfileAllergens(nextProfile.allergens.join(', '))
      setPage('profile')
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  async function saveProfile(event) {
    event.preventDefault()

    setLoading(true)
    setError('')
    setNotice('')

    try {
      const allergens = profileAllergens
        .split(',')
        .map((a) => a.trim())
        .filter(Boolean)

      const data = await request(
        `/auth/profile/${encodeURIComponent(userId)}`,
        {
          method: 'PUT',
          body: JSON.stringify({
            address: profile.address.trim(),
            diet: profile.diet,
            allergens,
            default_budget: Number(profile.default_budget),
          }),
        },
        token
      )

      const saved = data.profile || {
        ...profile,
        allergens,
      }

      setProfile(saved)
      setProfileAllergens(
        (saved.allergens || allergens).join(', ')
      )

      setNotice('Profile updated successfully!')
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  async function loadCart() {
    if (!isLoggedIn) {
      setPage('auth')
      return
    }

    setLoading(true)
    setError('')
    setPage('cart')

    try {
      const data = await request(
        `/cart/${encodeURIComponent(userId)}`,
        {},
        token
      )

      setCart(getArray(data))
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  async function addToCart(dish) {
    if (!isLoggedIn) {
      setError('Please log in before adding food to your cart.')
      setPage('auth')
      return
    }

    const dishId = dish.dish_id || dish.id

    if (!dishId) {
      setError('This dish does not have a valid dish ID.')
      return
    }

    setLoading(true)
    setError('')

    try {
      await request(
        `/cart/add-recommended?dish_id=${encodeURIComponent(dishId)}&quantity=1`,
        { method: 'POST' },
        token
      )

      setNotice(
        `${dish.name || dish.dish_name || 'Dish'} added to cart!`
      )

      await loadCart()
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  async function removeFromCart(item) {
    const dishId = item.dish_id || item.id

    try {
      await request(
        `/cart/remove?user_id=${encodeURIComponent(userId)}&dish_id=${encodeURIComponent(dishId)}`,
        { method: 'DELETE' },
        token
      )

      await loadCart()
    } catch (err) {
      setError(err.message)
    }
  }

  async function sendMessage(event) {
    event.preventDefault()

    if (!chatInput.trim()) return

    if (!isLoggedIn) {
      setError('Please log in to use Twiggy Genie AI.')
      setPage('auth')
      return
    }

    const message = chatInput.trim()

    setMessages((old) => [
      ...old,
      { role: 'user', text: message },
    ])

    setChatInput('')
    setLoading(true)
    setError('')

    try {
      const data = await request(
        '/genie/chat',
        {
          method: 'POST',
          body: JSON.stringify({ message }),
        },
        token
      )

      setMessages((old) => [
        ...old,
        {
          role: 'assistant',
          text:
            typeof data === 'string'
              ? data
              : JSON.stringify(data, null, 2),
        },
      ])
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  async function previewOrder() {
    if (!cart.length) {
      setError('Your cart is empty.')
      return
    }

    setLoading(true)
    setError('')

    try {
      const data = await request(
        `/orders/preview/${encodeURIComponent(userId)}`,
        { method: 'POST' },
        token
      )

      setConfirmation(data)
      setPage('checkout')
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  async function loadOrders() {
    if (!isLoggedIn) {
      setPage('auth')
      return
    }

    try {
      const data = await request(
        `/orders/history/${encodeURIComponent(userId)}`,
        {},
        token
      )

      setOrders(data.orders || [])
    } catch (err) {
      setError(err.message)
    }
  }

  async function refreshOrders() {
    if (!isLoggedIn) {
      setPage('auth')
      return
    }

    setError('')

    try {
      const data = await request(
        `/orders/history/${encodeURIComponent(userId)}`,
        {},
        token
      )

      setOrders(data.orders || [])

      if (orderId.trim()) {
        const latest = await request(
          `/orders/track/${encodeURIComponent(userId)}/${encodeURIComponent(orderId)}`,
          {},
          token
        )

        setOrderStatus(latest)
      }

      setNotice('Order history and tracking details refreshed!')
    } catch (err) {
      setError(err.message)
    }
  }

  async function selectOrder(order) {
    setOrderId(order.order_id)
    setError('')
    setLoading(true)

    try {
      const data = await request(
        `/orders/track/${encodeURIComponent(userId)}/${encodeURIComponent(order.order_id)}`,
        {},
        token
      )

      setOrderStatus(data)
    } catch (err) {
      setError(err.message)
      setOrderStatus(null)
    } finally {
      setLoading(false)
    }
  }

  async function cancelOrder() {
    if (!window.confirm('Are you sure you want to cancel this order?')) {
      return
    }

    setLoading(true)
    setError('')

    try {
      await request(
        `/orders/cancel/${encodeURIComponent(userId)}/${encodeURIComponent(orderId)}`,
        { method: 'POST' },
        token
      )

      const latest = await request(
        `/orders/track/${encodeURIComponent(userId)}/${encodeURIComponent(orderId)}`,
        {},
        token
      )

      const history = await request(
        `/orders/history/${encodeURIComponent(userId)}`,
        {},
        token
      )

      setOrderStatus(latest)
      setOrders(history.orders || [])
      setNotice('Order cancelled successfully!')
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  async function placeOrder() {
    const confirmationId =
      confirmation?.confirmation_id ||
      confirmation?.confirmationId

    if (!confirmationId) {
      setError('No confirmation ID was returned by the order preview.')
      return
    }

    setLoading(true)
    setError('')

    try {
      const confirmHighBudget = Boolean(
        confirmation.requires_budget_confirmation
      )

      const data = await request(
        `/orders/place/${encodeURIComponent(userId)}?confirmation_id=${encodeURIComponent(confirmationId)}&confirm_high_budget=${confirmHighBudget}`,
        { method: 'POST' },
        token
      )

      const newOrderId =
        data.order?.order_id ||
        data.order_id ||
        data.id ||
        ''

      if (!newOrderId) {
        throw new Error(
          'Order was placed, but the order ID was not returned.'
        )
      }

      setOrderId(newOrderId)
      setOrderStatus(null)
      setCart([])
      setConfirmation(null)
      setNotice('Your order has been placed successfully! 🎉')
      setPage('tracking')

      await loadOrders()
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  async function trackOrder() {
    if (!orderId.trim()) {
      setError('Please enter an order ID.')
      return
    }

    setLoading(true)
    setError('')

    try {
      const data = await request(
        `/orders/track/${encodeURIComponent(userId)}/${encodeURIComponent(orderId)}`,
        {},
        token
      )

      setOrderStatus(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  function dishCard(dish, index) {
    const id = dish.dish_id || dish.id || index
    const name = dish.name || dish.dish_name || 'Food item'
    const price = dish.price ?? dish.cost

    const restaurant = restaurants.find(
      (item) =>
        String(item.restaurant_id || item.id) ===
        String(dish.restaurant_id)
    )

    const restaurantName =
      dish.restaurant_name ||
      restaurant?.name ||
      restaurant?.restaurant_name ||
      selectedRestaurant?.name ||
      'Twiggy Genie'

    return (
      <article className="food-card" key={id}>
        <div className="food-image">
          <span>🍽️</span>
          <small>{dish.veg_type || 'Chef special'}</small>
        </div>

        <div className="food-info">
          <h3>{name}</h3>
          <p>{restaurantName}</p>

          <div className="food-meta">
            <strong>₹{price ?? '—'}</strong>
            <span>⭐ {dish.rating ?? 'New'}</span>
          </div>

          {dish.jain_friendly && (
            <span className="tag">Jain friendly</span>
          )}

          <button
            className="primary-btn add-btn"
            onClick={() => addToCart(dish)}
          >
            Add to cart +
          </button>
        </div>
      </article>
    )
  }

  return (
    <div className="app">
      <header className="navbar">
        <button className="brand" onClick={() => setPage('home')}>
          <span className="brand-icon">🌿</span>
          <span>
            Twiggy<span className="brand-highlight">Genie</span>
          </span>
        </button>

        <nav>
          <button onClick={() => setPage('home')}>Home</button>
          <button onClick={() => setPage('search')}>Explore food</button>
          <button onClick={() => setPage('chat')}>AI Genie ✨</button>
          <button onClick={loadCart}>Cart 🛒</button>

          <button
            onClick={() => {
              if (!isLoggedIn) {
                setPage('auth')
                return
              }

              setPage('tracking')
              setError('')
              setOrderStatus(null)
              loadOrders()
            }}
          >
            My Orders 📦
          </button>
        </nav>

        <div className="nav-account">
          {isLoggedIn ? (
            <>
              <button onClick={loadProfile}>
                Profile 👤
              </button>

              <button className="outline-btn" onClick={logout}>
                Logout
              </button>
            </>
          ) : (
            <button
              className="primary-btn"
              onClick={() => setPage('auth')}
            >
              Login
            </button>
          )}
        </div>
      </header>

      <main>
        {error && (
          <div className="alert error">
            {error}
            <button onClick={() => setError('')}>×</button>
          </div>
        )}

        {notice && (
          <div className="alert success">
            {notice}
            <button onClick={() => setNotice('')}>×</button>
          </div>
        )}

        {page === 'home' && (
          <>
            <section className="hero">
              <div className="hero-content">
                <span className="eyebrow">
                  YOUR PERSONAL FOOD COMPANION
                </span>

                <h1>
                  Cravings meet
                  <br />
                  <span>their Genie.</span>
                </h1>

                <p>
                  Discover delicious food, find your perfect meal and let AI
                  make ordering easier.
                </p>

                <div className="hero-actions">
                  <button
                    className="primary-btn"
                    onClick={() => setPage('search')}
                  >
                    Explore food →
                  </button>

                  <button
                    className="outline-btn"
                    onClick={() => setPage('chat')}
                  >
                    Ask Genie ✨
                  </button>
                </div>

                <div className="hero-stats">
                  <div>
                    <strong>120+</strong>
                    <span>Restaurants</span>
                  </div>

                  <div>
                    <strong>3000+</strong>
                    <span>Food choices</span>
                  </div>

                  <div>
                    <strong>AI</strong>
                    <span>Personalized picks</span>
                  </div>
                </div>
              </div>

              <div className="hero-art">
                <div className="hero-circle">
                  <span>🥗</span>
                </div>

                <div className="floating-card card-one">
                  ✨ Smart food picks
                </div>

                <div className="floating-card card-two">
                  ❤️ Made for your taste
                </div>
              </div>
            </section>

            <section className="section">
              <div className="section-heading">
                <div>
                  <span className="eyebrow">
                    FIND YOUR NEXT FAVOURITE
                  </span>
                  <h2>Restaurants near you</h2>
                </div>

                <select
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                >
                  {[
                    'Hyderabad',
                    'Bengaluru',
                    'Mumbai',
                    'Delhi',
                    'Chennai',
                    'Pune',
                  ].map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>

              <div className="restaurant-grid">
                {restaurants.map((restaurant, index) => (
                  <article
                    className="restaurant-card"
                    key={
                      restaurant.restaurant_id ||
                      restaurant.id ||
                      index
                    }
                  >
                    <div className="restaurant-art">
                      <span>{['🍛', '🥘', '🍜', '🍕'][index % 4]}</span>
                      <small>POPULAR</small>
                    </div>

                    <div className="restaurant-info">
                      <h3>
                        {restaurant.name ||
                          restaurant.restaurant_name}
                      </h3>

                      <p>
                        {restaurant.cuisine || 'Delicious food'} ·{' '}
                        {restaurant.city || city}
                      </p>

                      <div className="food-meta">
                        <span>⭐ {restaurant.rating ?? 'New'}</span>

                        <button
                          className="text-btn"
                          onClick={() => loadMenu(restaurant)}
                        >
                          View menu →
                        </button>
                      </div>
                    </div>
                  </article>
                ))}
              </div>

              {!restaurants.length && !loading && (
                <p className="empty">
                  No restaurants to display. Check that the backend is running.
                </p>
              )}
            </section>
          </>
        )}

        {page === 'auth' && (
          <section className="auth-section">
            <div className="auth-card">
              <span className="auth-icon">🌿</span>

              <span className="eyebrow">
                WELCOME TO TWIGGY GENIE
              </span>

              <h2>
                {authMode === 'login'
                  ? 'Welcome back!'
                  : 'Create your account'}
              </h2>

              <p>Sign in to discover food made for you.</p>

              <form onSubmit={authenticate}>
                {authMode === 'signup' && (
                  <>
                    <label>Full name</label>

                    <input
                      required
                      value={form.name}
                      onChange={(e) =>
                        setForm({ ...form, name: e.target.value })
                      }
                      placeholder="Your name"
                    />
                  </>
                )}

                <label>Email address</label>

                <input
                  required
                  type="email"
                  value={form.email}
                  onChange={(e) =>
                    setForm({ ...form, email: e.target.value })
                  }
                  placeholder="you@example.com"
                />

                <label>Password</label>

                <input
                  required
                  minLength="8"
                  type="password"
                  value={form.password}
                  onChange={(e) =>
                    setForm({ ...form, password: e.target.value })
                  }
                  placeholder="At least 8 characters"
                />

                {authMode === 'signup' && (
                  <>
                    <label>Delivery address</label>

                    <input
                      value={form.address}
                      onChange={(e) =>
                        setForm({ ...form, address: e.target.value })
                      }
                      placeholder="Your address"
                    />

                    <label>Food preference</label>

                    <select
                      value={form.diet}
                      onChange={(e) =>
                        setForm({ ...form, diet: e.target.value })
                      }
                    >
                      <option value="veg">Vegetarian</option>
                      <option value="non-veg">Non-vegetarian</option>
                      <option value="jain">Jain</option>
                    </select>

                    <label>Default budget (₹)</label>

                    <input
                      type="number"
                      min="1"
                      required
                      value={form.default_budget}
                      onChange={(e) =>
                        setForm({
                          ...form,
                          default_budget: e.target.value,
                        })
                      }
                    />
                  </>
                )}

                <button
                  className="primary-btn full-btn"
                  type="submit"
                  disabled={loading}
                >
                  {loading
                    ? 'Please wait...'
                    : authMode === 'login'
                      ? 'Login'
                      : 'Create account'}
                </button>
              </form>

              <p className="auth-switch">
                {authMode === 'login'
                  ? "Don't have an account?"
                  : 'Already have an account?'}

                <button
                  className="text-btn"
                  onClick={() =>
                    setAuthMode(
                      authMode === 'login' ? 'signup' : 'login'
                    )
                  }
                >
                  {authMode === 'login' ? 'Sign up' : 'Login'}
                </button>
              </p>
            </div>
          </section>
        )}

        {page === 'profile' && (
          <section className="section">
            <div className="section-heading">
              <div>
                <span className="eyebrow">YOUR ACCOUNT</span>
                <h2>My Profile 👤</h2>
                <p>Manage your delivery address and food preferences.</p>
              </div>
            </div>

            <form className="auth-card" onSubmit={saveProfile}>
              <label>Delivery address</label>

              <input
                required
                value={profile.address}
                onChange={(e) =>
                  setProfile({
                    ...profile,
                    address: e.target.value,
                  })
                }
                placeholder="e.g. Hyderabad, Telangana, India"
              />

              <label>Food preference</label>

              <select
                value={profile.diet}
                onChange={(e) =>
                  setProfile({
                    ...profile,
                    diet: e.target.value,
                  })
                }
              >
                <option value="veg">Vegetarian</option>
                <option value="non-veg">Non-vegetarian</option>
                <option value="jain">Jain</option>
              </select>

              <label>Allergens (comma-separated)</label>

              <input
                value={profileAllergens}
                onChange={(e) =>
                  setProfileAllergens(e.target.value)
                }
                placeholder="e.g. peanuts, milk"
              />

              <label>Default budget (₹)</label>

              <input
                type="number"
                min="1"
                required
                value={profile.default_budget}
                onChange={(e) =>
                  setProfile({
                    ...profile,
                    default_budget: e.target.value,
                  })
                }
              />

              <button
                className="primary-btn full-btn"
                type="submit"
                disabled={loading}
              >
                {loading ? 'Saving...' : 'Save profile'}
              </button>
            </form>
          </section>
        )}

        {page === 'search' && (
          <section className="section">
            <div className="section-heading">
              <div>
                <span className="eyebrow">
                  DISCOVER SOMETHING DELICIOUS
                </span>
                <h2>Explore food</h2>
              </div>
            </div>

            <form className="filter-panel" onSubmit={searchDishes}>
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search dishes..."
              />

              <select
                value={city}
                onChange={(e) => setCity(e.target.value)}
              >
                {[
                  'Hyderabad',
                  'Bengaluru',
                  'Mumbai',
                  'Delhi',
                  'Chennai',
                  'Pune',
                ].map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>

              <select
                value={filters.veg_type}
                onChange={(e) =>
                  setFilters({
                    ...filters,
                    veg_type: e.target.value,
                  })
                }
              >
                <option value="">All food types</option>
                <option value="veg">Vegetarian</option>
                <option value="egg">Contains egg</option>
                <option value="nonveg">Non-vegetarian</option>
              </select>

              <input
                type="number"
                min="1"
                value={filters.max_price}
                onChange={(e) =>
                  setFilters({
                    ...filters,
                    max_price: e.target.value,
                  })
                }
                placeholder="Maximum price"
              />

              <label className="filter-check">
                <input
                  type="checkbox"
                  checked={filters.jain_friendly}
                  onChange={(e) =>
                    setFilters({
                      ...filters,
                      jain_friendly: e.target.checked,
                    })
                  }
                />
                Jain friendly
              </label>

              <button
                className="primary-btn"
                type="submit"
                disabled={loading}
              >
                {loading ? 'Searching...' : 'Search food'}
              </button>
            </form>

            <div className="food-grid">
              {dishes.map((dish, index) => dishCard(dish, index))}
            </div>

            {!dishes.length && !loading && (
              <p className="empty">
                No dishes found. Try changing your search or filters.
              </p>
            )}
          </section>
        )}

        {page === 'menu' && (
          <section className="section">
            <button
              className="text-btn"
              onClick={() => setPage('home')}
            >
              ← Back to restaurants
            </button>

            <div className="section-heading">
              <div>
                <span className="eyebrow">RESTAURANT MENU</span>
                <h2>
                  {selectedRestaurant?.name ||
                    selectedRestaurant?.restaurant_name ||
                    'Restaurant menu'}
                </h2>
              </div>
            </div>

            {loading && <p className="empty">Loading menu...</p>}

            <div className="food-grid">
              {dishes.map((dish, index) => dishCard(dish, index))}
            </div>

            {!dishes.length && !loading && (
              <p className="empty">No menu items found.</p>
            )}
          </section>
        )}

        {page === 'chat' && (
          <section className="section chat-section">
            <div className="section-heading">
              <div>
                <span className="eyebrow">
                  YOUR AI FOOD ASSISTANT
                </span>
                <h2>Chat with Twiggy Genie ✨</h2>
                <p>Tell Genie your cravings, preferences, or budget.</p>
              </div>
            </div>

            <div className="chat-box">
              <div className="chat-messages">
                {messages.map((message, index) => (
                  <div
                    key={index}
                    className={`chat-message ${message.role}`}
                  >
                    <strong>
                      {message.role === 'assistant'
                        ? '🌿 Genie'
                        : 'You'}
                    </strong>

                    <p>{message.text}</p>
                  </div>
                ))}

                {loading && (
                  <div className="chat-message assistant">
                    <strong>🌿 Genie</strong>
                    <p>Thinking...</p>
                  </div>
                )}
              </div>

              <form className="chat-form" onSubmit={sendMessage}>
                <input
                  value={chatInput}
                  onChange={(e) => setChatInput(e.target.value)}
                  placeholder="What would you like to eat?"
                />

                <button
                  className="primary-btn"
                  type="submit"
                  disabled={loading}
                >
                  Send →
                </button>
              </form>
            </div>
          </section>
        )}

        {page === 'cart' && (
          <section className="section">
            <div className="section-heading">
              <div>
                <span className="eyebrow">YOUR FOOD SELECTION</span>
                <h2>Your cart 🛒</h2>
              </div>
            </div>

            {cart.length ? (
              <>
                <div className="cart-list">
                  {cart.map((item, index) => {
                    const name =
                      item.name ||
                      item.dish_name ||
                      item.dish?.name ||
                      'Food item'

                    const quantity = item.quantity || 1
                    const price =
                      item.price ?? item.dish?.price ?? 0

                    return (
                      <article
                        className="cart-item"
                        key={item.dish_id || item.id || index}
                      >
                        <div>
                          <h3>{name}</h3>
                          <p>Quantity: {quantity}</p>
                          <strong>
                            ₹{Number(price) * Number(quantity)}
                          </strong>
                        </div>

                        <button
                          className="outline-btn"
                          onClick={() => removeFromCart(item)}
                        >
                          Remove
                        </button>
                      </article>
                    )
                  })}
                </div>

                <button
                  className="primary-btn"
                  onClick={previewOrder}
                  disabled={loading}
                >
                  {loading ? 'Please wait...' : 'Preview order →'}
                </button>
              </>
            ) : (
              <div className="empty">
                <h3>Your cart is empty</h3>
                <p>Explore food and add your favourite dishes.</p>

                <button
                  className="primary-btn"
                  onClick={() => setPage('search')}
                >
                  Explore food
                </button>
              </div>
            )}
          </section>
        )}

        {page === 'checkout' && confirmation && (
          <section className="section">
            <div className="section-heading">
              <div>
                <span className="eyebrow">REVIEW YOUR ORDER</span>
                <h2>Order confirmation</h2>
              </div>
            </div>

            <div className="checkout-card">
              <h3>{confirmation.restaurant || 'Your restaurant'}</h3>

              {(confirmation.items || []).map((item, index) => (
                <div
                  className="cart-item"
                  key={item.dish_id || index}
                >
                  <div>
                    <h3>{item.name}</h3>
                    <p>Quantity: {item.quantity}</p>
                  </div>

                  <strong>₹{item.item_total}</strong>
                </div>
              ))}

              <div className="checkout-total">
                <span>Total amount</span>
                <strong>₹{confirmation.total_amount}</strong>
              </div>

              <p>
                Estimated delivery:{' '}
                {confirmation.estimated_delivery_minutes ?? '—'} minutes
              </p>

              {confirmation.budget_warning && (
                <div className="alert error">
                  {confirmation.budget_warning}
                </div>
              )}

              <button
                className="primary-btn"
                onClick={placeOrder}
                disabled={loading}
              >
                {loading
                  ? 'Placing order...'
                  : 'Confirm and place order'}
              </button>

              <button
                className="outline-btn"
                onClick={() => {
                  setConfirmation(null)
                  setPage('cart')
                }}
              >
                Go back to cart
              </button>
            </div>
          </section>
        )}

        {page === 'tracking' && (
          <section className="section">
            <div className="section-heading">
              <div>
                <span className="eyebrow">ORDER UPDATES</span>
                <h2>My Orders 📦</h2>
              </div>
            </div>

            <div className="tracking-card">
              <h3>Track an order</h3>

              <form
                className="chat-form"
                onSubmit={(e) => {
                  e.preventDefault()
                  trackOrder()
                }}
              >
                <input
                  value={orderId}
                  onChange={(e) => setOrderId(e.target.value)}
                  placeholder="Enter your order ID"
                />

                <button
                  className="primary-btn"
                  type="submit"
                  disabled={loading}
                >
                  Track order
                </button>
              </form>

              {orderStatus && (
                <div className="order-result">
                  <h3>Order details</h3>

                  <p>
                    Order ID:{' '}
                    {orderStatus.order?.order_id || orderId}
                  </p>

                  <p>
                    Status:{' '}
                    {orderStatus.order?.status ||
                      orderStatus.status ||
                      'Unknown'}
                  </p>

                  <p>
                    Total: ₹
                    {orderStatus.order?.total_amount ?? '—'}
                  </p>

                  {(orderStatus.order?.status ||
                    orderStatus.status) === 'PLACED' && (
                    <button
                      className="primary-btn"
                      onClick={cancelOrder}
                      disabled={loading}
                    >
                      Cancel Order
                    </button>
                  )}
                </div>
              )}
            </div>

            <div className="section-heading">
              <h2>Order history</h2>

              <button
                className="outline-btn"
                onClick={refreshOrders}
                disabled={loading}
              >
                Refresh
              </button>
            </div>

            {orders.length ? (
              <div className="cart-list">
                {orders.map((order, index) => (
                  <article
                    className="cart-item"
                    key={order.order_id || index}
                  >
                    <div>
                      <h3>
                        Order #{String(order.order_id).slice(0, 8)}
                      </h3>

                      <p>Status: {order.status || 'Unknown'}</p>
                      <p>Total: ₹{order.total_amount ?? '—'}</p>
                    </div>

                    <button
                      className="outline-btn"
                      onClick={() => selectOrder(order)}
                      disabled={loading}
                    >
                      Select order
                    </button>
                  </article>
                ))}
              </div>
            ) : (
              <p className="empty">No previous orders found.</p>
            )}
          </section>
        )}
      </main>

      <footer className="footer">
        <h3>🌿 TwiggyGenie</h3>
        <p>Good food. Smart choices. A little bit of magic. ✨</p>
        <p>AI-powered food ordering application</p>
      </footer>
    </div>
  )
}

export default App
