import { useEffect, useState } from 'react'
import { BrowserRouter, Link, Navigate, NavLink, Route, Routes, useNavigate, useParams } from 'react-router-dom'
import { Search, ShoppingCart, User, Home, Grid3X3, Package, Phone, Plus, Minus, ArrowLeft, ClipboardCheck, Languages } from 'lucide-react'
import i18n from 'i18next'
import { initReactI18next, useTranslation } from 'react-i18next'
import { create } from 'zustand'
import './App.css'

const translations = {
  hi: { translation: {
    brand: 'अपना किराना', tagline: 'आपकी अपनी दुकान, अब आपके फोन पर।', search: 'सामान खोजें',
    categories: 'सभी श्रेणियाँ', viewAll: 'सभी श्रेणियाँ देखें', home: 'होम', cart: 'कार्ट',
    account: 'खाता', admin: 'मालिक', add: 'जोड़ें', checkout: 'चेकआउट', order: 'ऑर्डर करें',
    login: 'लॉगिन', email: 'ईमेल', phone: 'मोबाइल नंबर', name: 'पूरा नाम',
    delivery: 'डिलीवरी', manualPay: 'अभी ऑनलाइन भुगतान की ज़रूरत नहीं है। दुकान से फोन पर या डिलीवरी के समय भुगतान कर सकते हैं।',
    empty: 'आपका कार्ट खाली है', addProduct: 'सामान जोड़ें', stock: 'स्टॉक उपलब्ध',
    adminTitle: 'दुकान प्रबंधन', products: 'सामान', orders: 'ऑर्डर', inventory: 'स्टॉक',
    deliveryMode: 'डिलीवरी मोड', delivered: 'डिलीवरी पूरी', create: 'नया सामान जोड़ें',
    orderHistory: 'मेरे ऑर्डर', loadingError: 'सामान लोड नहीं हो सका। फिर से कोशिश करें।',
    loading: 'लोड हो रहा है…', noResults: 'कोई सामान नहीं मिला।', retry: 'फिर से कोशिश करें',
    deliveryUnavailable: 'डिलीवरी पूरी करने की सुविधा अभी उपलब्ध नहीं है।',
    processing: 'प्रक्रिया जारी है…', deliveryDate: 'डिलीवरी की तारीख', deliveryFee: 'डिलीवरी शुल्क', total: 'कुल',
    savedAddress: 'सहेजा हुआ पता', newAddress: 'नया पता', village: 'गाँव', subtotal: 'उप-कुल',
    orderConfirmed: 'ऑर्डर पक्का हुआ: {{orderNumber}}', decrease: '{{name}} की संख्या घटाएँ', increase: '{{name}} की संख्या बढ़ाएँ',
    devLoginHint: 'स्थानीय टेस्ट लॉगिन के लिए backend में DEV_LOGIN_ENABLED=true करें। प्रोडक्शन लॉगिन अभी उपलब्ध नहीं है।',
    paymentStatuses: { PENDING: 'बाकी', PAID: 'भुगतान हुआ', PARTIALLY_PAID: 'आंशिक भुगतान' },
    noCategories: 'कोई श्रेणी नहीं मिली।', noProducts: 'इस श्रेणी में कोई सामान उपलब्ध नहीं है।',
    statuses: { PLACED: 'ऑर्डर मिला', CONFIRMED: 'ऑर्डर पक्का', PACKING: 'पैक हो रहा है', READY_FOR_DELIVERY: 'डिलीवरी के लिए तैयार', OUT_FOR_DELIVERY: 'रास्ते में', DELIVERED: 'डिलीवर हुआ', CANCELLED: 'रद्द', DELIVERY_FAILED: 'डिलीवरी नहीं हुई', RESCHEDULED: 'फिर से तय' }
  }},
  en: { translation: {
    brand: 'Apna Kirana', tagline: 'Your own shop, now in your phone.', search: 'Search products',
    categories: 'All categories', viewAll: 'View all categories', home: 'Home', cart: 'Cart',
    account: 'Account', admin: 'Owner', add: 'Add', checkout: 'Checkout', order: 'Place order',
    login: 'Login', email: 'Email', phone: 'Mobile number', name: 'Full name',
    delivery: 'Delivery', manualPay: 'No online payment is required now. The shopkeeper may call or collect payment at delivery.',
    empty: 'Your cart is empty', addProduct: 'Add products', stock: 'in stock',
    adminTitle: 'Store management', products: 'Products', orders: 'Orders', inventory: 'Inventory',
    deliveryMode: 'Delivery mode', delivered: 'Mark delivered', create: 'Add product',
    orderHistory: 'My orders', loadingError: 'Could not load products. Please try again.',
    loading: 'Loading…', noResults: 'No matching products found.', retry: 'Try again',
    deliveryUnavailable: 'Delivery completion is not available yet.',
    processing: 'Processing…', deliveryDate: 'Delivery date', deliveryFee: 'Delivery fee', total: 'Total',
    savedAddress: 'Saved address', newAddress: 'New address', village: 'Village', subtotal: 'Subtotal',
    orderConfirmed: 'Order confirmed: {{orderNumber}}', decrease: 'Decrease {{name}}', increase: 'Increase {{name}}',
    devLoginHint: 'Local test login requires DEV_LOGIN_ENABLED=true on the backend. Production authentication is not configured.',
    paymentStatuses: { PENDING: 'Pending', PAID: 'Paid', PARTIALLY_PAID: 'Partially paid' },
    noCategories: 'No matching categories found.', noProducts: 'No products are available in this category.',
    statuses: { PLACED: 'Placed', CONFIRMED: 'Confirmed', PACKING: 'Packing', READY_FOR_DELIVERY: 'Ready for delivery', OUT_FOR_DELIVERY: 'Out for delivery', DELIVERED: 'Delivered', CANCELLED: 'Cancelled', DELIVERY_FAILED: 'Delivery failed', RESCHEDULED: 'Rescheduled' }
  }}
}

const categoryFallbackArt: Record<string, string> = {
  grains: '🌾', oils: '🫗', spices: '🌶️', basics: '🧂', essentials: '🏠',
  dairy: '🥛', snacks: '🍪', beverages: '☕', 'instant-food': '🍜', beauty: '💄',
  'personal-care': '🧴', 'hair-skin': '✨', 'home-cleaning': '🧹',
  'toilet-cleaning': '🚽', laundry: '👕', dishwashing: '🍽️', 'baby-care': '🧸',
  pooja: '🪔', 'dry-fruits': '🥜', produce: '🍎', stationery: '✏️', other: '📦',
}

function CategoryArtwork({ category, language }: { category: { slug: string; image_url?: string | null; name_hi: string; name_en: string }; language: string }) {
  const [failed, setFailed] = useState(false)
  if (category.image_url && !failed) {
    return <img className="category-image" src={category.image_url} alt={language === 'hi' ? category.name_hi : category.name_en} onError={() => setFailed(true)} />
  }
  return <span aria-hidden="true">{categoryFallbackArt[category.slug] || '🛒'}</span>
}

i18n.use(initReactI18next).init({
  resources: translations,
  lng: localStorage.getItem('locale') || 'hi',
  fallbackLng: 'en',
  interpolation: { escapeValue: false },
})

type CartItem = { id: number; product_id: number; name: string; name_en?: string; name_hi?: string; quantity: number; price_paise: number; available: number }
type AddressOption = { id: number; label: string; recipient_name: string; recipient_phone: string; village: string; is_default: boolean }
type OrderRequest = { address_id: number; idempotency_key: string; items: { product_id: number; quantity: number }[] }
type SessionStatus = 'unknown' | 'authenticated' | 'anonymous'
type StoreState = { session: SessionStatus; guestKey: string; cart: CartItem[]; subtotal: number; setSession: () => void; setCart: (items: CartItem[], subtotal: number) => void }
const useStore = create<StoreState>((set) => ({
  session: 'unknown',
  guestKey: localStorage.getItem('ak_guest') || '',
  cart: [],
  subtotal: 0,
  setSession: () => set({ session: 'authenticated' }),
  setCart: (cart, subtotal) => set({ cart, subtotal }),
}))

function apiErrorMessage(detail: unknown): string {
  if (typeof detail === 'string' && detail.trim()) return detail
  if (Array.isArray(detail)) {
    const messages = detail.map((entry: unknown): string | null => {
      if (!entry || typeof entry !== 'object') return null
      if ('msg' in entry && typeof entry.msg === 'string') return entry.msg
      if ('message' in entry && typeof entry.message === 'string') return entry.message
      return null
    }).filter((message): message is string => message !== null)
    if (messages.length) return messages.join('; ')
  }
  return 'Request failed'
}

function createIdempotencyKey(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(16))
  bytes[6] = (bytes[6] & 0x0f) | 0x40
  bytes[8] = (bytes[8] & 0x3f) | 0x80
  const hex = Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('')
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`
}

const api = async (path: string, options: RequestInit = {}) => {
  const guestKey = useStore.getState().guestKey
  const headers = new Headers(options.headers)
  headers.set('Content-Type', 'application/json')
  if (guestKey) headers.set('X-Guest-Key', guestKey)
  const method = (options.method || 'GET').toUpperCase()
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    const csrf = document.cookie.split('; ').find(cookie => cookie.startsWith('ak_csrf='))?.split('=').slice(1).join('=')
    if (csrf) headers.set('X-CSRF-Token', decodeURIComponent(csrf))
  }
  const response = await fetch(`/api/v1${path}`, { ...options, headers, credentials: 'include' })
  const body = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(apiErrorMessage(body.detail))
  return body
}

async function refreshCart() {
  const data = await api('/cart')
  useStore.getState().setCart(data.items || [], data.subtotal_paise || 0)
  return data
}

async function addCartProduct(productId: number) {
  const data = await api('/cart/items', { method: 'POST', body: JSON.stringify({ product_id: productId, quantity: 1 }) })
  if (data.guest_key) {
    localStorage.setItem('ak_guest', data.guest_key)
    useStore.setState({ guestKey: data.guest_key })
  }
  await refreshCart()
}

function LanguageToggle() {
  const [locale, setLocale] = useState(i18n.language)
  const toggle = () => {
    const next = locale === 'hi' ? 'en' : 'hi'
    i18n.changeLanguage(next)
    localStorage.setItem('locale', next)
    setLocale(next)
  }
  return <button className="language-toggle" onClick={toggle} aria-label={locale === 'hi' ? 'भाषा बदलें' : 'Change language'}><Languages size={18} /><span>{locale === 'hi' ? 'EN' : 'हिंदी'}</span></button>
}

function Header() {
  const { t } = useTranslation()
  return <header className="app-header"><Link className="brand" to="/"><span className="brand-mark">अ</span><span><strong>{t('brand')}</strong><small>{t('tagline')}</small></span></Link><div className="header-actions"><LanguageToggle /><Link className="icon-button" to="/account" aria-label={t('account')}><User size={21}/></Link></div></header>
}

function BottomNav() {
  const { t } = useTranslation()
  return <nav className="bottom-nav" aria-label="Main navigation"><NavLink to="/" end><Home size={21}/><span>{t('home')}</span></NavLink><NavLink to="/categories"><Grid3X3 size={21}/><span>{t('categories')}</span></NavLink><NavLink to="/cart"><ShoppingCart size={21}/><span>{t('cart')}</span></NavLink><NavLink to="/account/orders"><Package size={21}/><span>{t('orderHistory')}</span></NavLink><NavLink to="/account"><User size={21}/><span>{t('account')}</span></NavLink></nav>
}

function HomePage() {
  const { t, i18n } = useTranslation()
  const [categories, setCategories] = useState<any[]>([])
  const [products, setProducts] = useState<any[]>([])
  const [search, setSearch] = useState('')
  const [addedProductId, setAddedProductId] = useState<number | null>(null)
  const [categoriesError, setCategoriesError] = useState('')
  const [productsError, setProductsError] = useState('')
  const [productsLoading, setProductsLoading] = useState(true)
  useEffect(() => {
    api('/categories').then(setCategories).catch(() => setCategoriesError(t('loadingError')))
  }, [t])
  useEffect(() => {
    let active = true
    const timer = window.setTimeout(() => {
      setProductsLoading(true)
      setProductsError('')
      const query = search.trim()
      api(`/products${query ? `?search=${encodeURIComponent(query)}` : ''}`)
        .then(data => { if (active) setProducts(data) })
        .catch(() => { if (active) setProductsError(t('loadingError')) })
        .finally(() => { if (active) setProductsLoading(false) })
    }, 250)
    return () => {
      active = false
      window.clearTimeout(timer)
    }
  }, [search, t])
  const addToCart = async (productId: number) => {
    try {
      await addCartProduct(productId)
      setAddedProductId(productId)
      window.setTimeout(() => setAddedProductId(current => current === productId ? null : current), 1400)
    } catch (error: any) { setProductsError(error.message) }
  }
  const featured = categories.filter(c => c.is_featured).slice(0, 8)
  return <main>
    <section className="search-wrap"><Search size={20}/><input aria-label={t('search')} value={search} onChange={e=>setSearch(e.target.value)} placeholder={t('search')}/></section>
    <section className="hero-card"><div><span className="eyebrow">अपना किराना • {t('delivery')}</span><h1>{t('tagline')}</h1><p>{i18n.language === 'hi' ? 'ग्रामीण परिवारों के लिए रोज़मर्रा का सामान, अब आसान ऑर्डर।' : 'Daily essentials for village homes, now easy to order.'}</p></div><div className="hero-illustration" aria-hidden="true">🛍️</div></section>
    <section><div className="section-heading"><h2>{t('categories')}</h2><Link to="/categories">{t('viewAll')} →</Link></div>{categoriesError && <p className="error-message" role="alert">{categoriesError}</p>}<div className="category-grid">{featured.map(c => <Link className="category-card" to={`/categories/${c.slug}`} key={c.id}><div className="category-art"><CategoryArtwork category={c} language={i18n.language}/></div><span>{i18n.language === 'hi' ? c.name_hi : c.name_en}</span></Link>)}</div></section>
    <section><div className="section-heading"><h2>{i18n.language === 'hi' ? 'आज के लोकप्रिय सामान' : 'Popular today'}</h2></div>{productsError && <p className="error-message" role="alert">{productsError}</p>}{productsLoading && <p role="status">{t('loading')}</p>}{!productsLoading && !productsError && products.length === 0 && <p className="empty-state">{t('noResults')}</p>}<div className="product-grid">{products.map(p => <article className="product-card" key={p.id}><Link to={`/products/${p.slug}`} className="product-image" aria-label={i18n.language === 'hi' ? p.name_hi : p.name_en}>{p.image_url ? <img loading="lazy" src={p.image_url} alt={i18n.language === 'hi' ? p.name_hi : p.name_en}/> : <span>🛒</span>}</Link><div className="product-copy"><h3><Link to={`/products/${p.slug}`}>{i18n.language === 'hi' ? p.name_hi : p.name_en}</Link></h3><p>{p.pack_size} {p.unit}</p><strong>₹{(p.price_paise/100).toFixed(2)}</strong><small>{p.stock} {t('stock')}</small></div><button className="add-button" onClick={()=>addToCart(p.id)} aria-live="polite" disabled={p.stock < 1}><Plus size={17}/>{addedProductId === p.id ? (i18n.language === 'hi' ? 'जुड़ गया' : 'Added') : t('add')}</button></article>)}</div></section>
  </main>
}

function CategoriesPage() {
  const { i18n, t } = useTranslation()
  const [categories, setCategories] = useState<any[]>([])
  const [search, setSearch] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  useEffect(() => {
    let active = true
    setLoading(true)
    setError('')
    api('/categories')
      .then(data => { if (active) setCategories(data) })
      .catch(() => { if (active) setError(i18n.language === 'hi' ? 'श्रेणियाँ लोड नहीं हो सकीं।' : 'Could not load categories.') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [i18n.language])
  const visible = categories.filter(c => `${c.name_en} ${c.name_hi}`.toLowerCase().includes(search.toLowerCase()))
  return <main><div className="page-title"><h1>{i18n.language === 'hi' ? 'सभी श्रेणियाँ' : 'All categories'}</h1></div><section className="search-wrap"><Search size={20}/><input aria-label={i18n.language === 'hi' ? 'श्रेणियाँ खोजें' : 'Search categories'} value={search} onChange={event => setSearch(event.target.value)} placeholder={i18n.language === 'hi' ? 'श्रेणियाँ खोजें' : 'Search categories'}/></section>{error && <p className="error-message" role="alert">{error}</p>}{loading && <p role="status">{t('loading')}</p>}{!loading && !error && visible.length === 0 && <p className="empty-state">{t('noCategories')}</p>}<div className="category-directory">{visible.map(c => <Link to={`/categories/${c.slug}`} className="directory-card" key={c.id}><div className="directory-art"><CategoryArtwork category={c} language={i18n.language}/></div><strong>{i18n.language === 'hi' ? c.name_hi : c.name_en}</strong></Link>)}</div></main>
}

function CategoryPage() {
  const { i18n, t } = useTranslation()
  const { slug } = useParams()
  const [products, setProducts] = useState<any[]>([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [notice, setNotice] = useState('')
  const [addingProductId, setAddingProductId] = useState<number | null>(null)
  useEffect(() => {
    let active = true
    setLoading(true)
    setError('')
    api(`/products?category=${encodeURIComponent(slug || '')}`)
      .then(data => { if (active) setProducts(data) })
      .catch(err => { if (active) setError(err.message) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [slug])
  const add = async (productId: number) => {
    setAddingProductId(productId)
    try {
      await addCartProduct(productId)
      setError('')
      setNotice(i18n.language === 'hi' ? 'सामान कार्ट में जोड़ दिया गया।' : 'Product added to cart.')
    } catch (err: any) { setError(err.message) } finally { setAddingProductId(null) }
  }
  return <main><Link className="back-link" to="/categories"><ArrowLeft size={18}/>{t('categories')}</Link>{error && <p className="error-message" role="alert">{error}</p>}{notice && <p className="notice" role="status">{notice}</p>}{loading && <p role="status">{t('loading')}</p>}{!loading && !error && products.length === 0 && <p className="empty-state">{t('noProducts')}</p>}<div className="product-grid">{products.map(p => <article className="product-card" key={p.id}><Link to={`/products/${p.slug}`} className="product-image">{p.image_url ? <img loading="lazy" src={p.image_url} alt={i18n.language === 'hi' ? p.name_hi : p.name_en}/> : <span>🛒</span>}</Link><div className="product-copy"><h3><Link to={`/products/${p.slug}`}>{i18n.language === 'hi' ? p.name_hi : p.name_en}</Link></h3><p>{p.pack_size} {p.unit}</p><strong>₹{(p.price_paise/100).toFixed(2)}</strong><small>{p.stock} {t('stock')}</small></div><button className="add-button" onClick={()=>add(p.id)} disabled={p.stock < 1 || addingProductId === p.id}><Plus size={17}/>{addingProductId === p.id ? t('loading') : t('add')}</button></article>)}</div></main>
}

function ProductPage() {
  const { i18n, t } = useTranslation()
  const { slug } = useParams()
  const [product, setProduct] = useState<any>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [notice, setNotice] = useState('')
  const [adding, setAdding] = useState(false)
  useEffect(() => {
    let active = true
    setLoading(true)
    setProduct(null)
    setError('')
    api(`/products/${encodeURIComponent(slug || '')}`)
      .then(data => { if (active) setProduct(data) })
      .catch(err => { if (active) setError(err.message) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [slug])
  const add = async () => {
    if (!product) return
    setAdding(true)
    try {
      await addCartProduct(product.id)
      setError('')
      setNotice(i18n.language === 'hi' ? 'सामान कार्ट में जोड़ दिया गया।' : 'Product added to cart.')
    } catch (err: any) { setError(err.message) } finally { setAdding(false) }
  }
  if (error) return <main><p className="error-message" role="alert">{error}</p><Link className="back-link" to="/">{t('home')}</Link></main>
  if (loading || !product) return <main><div className="empty-state" role="status">{t('loading')}</div></main>
  return <main><div className="product-detail"><div className="product-detail-image">{product.image_url ? <img src={product.image_url} alt={i18n.language === 'hi' ? product.name_hi : product.name_en}/> : <span>🛒</span>}</div><div><h1>{i18n.language === 'hi' ? product.name_hi : product.name_en}</h1><p>{product.pack_size} {product.unit}</p><strong>₹{(product.price_paise/100).toFixed(2)}</strong><p>{i18n.language === 'hi' ? product.description_hi : product.description_en}</p><p>{product.stock} {t('stock')}</p><button className="primary-button" disabled={product.stock < 1 || adding} onClick={add}>{adding ? t('loading') : t('add')}</button>{error && <p className="error-message" role="alert">{error}</p>}{notice && <p className="notice" role="status">{notice}</p>}</div></div></main>
}

function CartPage() {
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const session = useStore(s => s.session)
  const [cart, setCart] = useState<any>({ items: [], subtotal_paise: 0 })
  const [error, setError] = useState('')
  useEffect(() => { api('/cart').then(setCart).catch(err => setError(err.message)) }, [])
  const items = cart.items || []
  const changeQuantity = async (item: CartItem, quantity: number) => {
    try {
      if (quantity < 1) await api(`/cart/items/${item.id}`, { method: 'DELETE' })
      else await api(`/cart/items/${item.id}`, { method: 'PATCH', body: JSON.stringify({ quantity }) })
      setCart(await api('/cart'))
      setError('')
    } catch (err: any) { setError(err.message) }
  }
  return <main><div className="page-title"><h1>{t('cart')}</h1></div>{error && <div className="error-message" role="alert">{error}</div>}{items.length === 0 ? <div className="empty-state"><ShoppingCart size={48}/><h2>{t('empty')}</h2><Link className="primary-button" to="/">{t('addProduct')}</Link></div> : <><div className="cart-list">{items.map((item: CartItem) => { const name = i18n.language === 'hi' ? item.name_hi || item.name : item.name_en || item.name; return <div className="cart-row" key={item.id}><div className="cart-thumb">🛒</div><div><strong>{name}</strong><p>₹{(item.price_paise/100).toFixed(2)}</p></div><div className="quantity"><button aria-label={t('decrease', { name })} onClick={()=>changeQuantity(item,item.quantity-1)}><Minus size={16}/></button><span>{item.quantity}</span><button aria-label={t('increase', { name })} onClick={()=>changeQuantity(item,item.quantity+1)} disabled={item.quantity >= item.available}><Plus size={16}/></button></div></div>})}</div><div className="cart-summary"><div><span>{t('subtotal')}</span><strong>₹{((cart.subtotal_paise||0)/100).toFixed(2)}</strong></div><button className="primary-button" onClick={()=>navigate(session === 'authenticated' ? '/checkout' : '/login')}>{t('checkout')}</button></div></>}</main>
}

function ProtectedRoute({ children, role }: { children: React.ReactNode; role?: 'customer' | 'admin' }) {
  const session = useStore(s => s.session)
  const [authorized, setAuthorized] = useState<boolean | null>(null)
  useEffect(() => {
    if (session === 'anonymous') { setAuthorized(false); return }
    api('/auth/me').then(user => {
      useStore.setState({ session: 'authenticated' })
      setAuthorized(!role || user.role === role)
    }).catch(() => {
      useStore.setState({ session: 'anonymous' })
      setAuthorized(false)
    })
  }, [session, role])
  if (authorized === null) return <main><div className="empty-state">Loading…</div></main>
  if (!authorized) return <Navigate to="/login" replace />
  return children
}

function LoginPage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const submit = async (event: React.FormEvent) => {
    event.preventDefault()
    if (pending) return
    setPending(true)
    setError('')
    try {
      const guestKey = useStore.getState().guestKey
      const payload: { email: string; guest_key?: string } = { email }
      if (guestKey) payload.guest_key = guestKey
      const data = await api('/auth/dev-login', { method: 'POST', body: JSON.stringify(payload) })
      useStore.getState().setSession()
      localStorage.removeItem('ak_guest')
      useStore.setState({ guestKey: '' })
      navigate(data.user.role === 'admin' ? '/admin' : '/checkout')
    } catch (error: any) { setError(error.message) } finally { setPending(false) }
  }
  return <main className="auth-layout"><form className="auth-card" onSubmit={submit}><h1>{t('login')}</h1><label>{t('email')}<input type="email" required value={email} onChange={e=>setEmail(e.target.value)}/></label>{error && <p className="error-message" role="alert">{error}</p>}<button className="primary-button" type="submit" disabled={pending}>{pending ? t('processing') : t('login')}</button><p className="demo-note">{t('devLoginHint')}</p></form></main>
}

function CheckoutPage() {
  const { t } = useTranslation()
  const [cart, setCart] = useState<CartItem[]>([])
  const [addresses, setAddresses] = useState<AddressOption[]>([])
  const [addressId, setAddressId] = useState<number | null>(null)
  const [quote, setQuote] = useState<any>(null)
  const [phone, setPhone] = useState('')
  const [name, setName] = useState('')
  const [village, setVillage] = useState('')
  const [message, setMessage] = useState('')
  const [messageType, setMessageType] = useState<'success' | 'error' | ''>('')
  const [pending, setPending] = useState(false)
  const [idempotencyKey] = useState(createIdempotencyKey)
  const [submittedOrder, setSubmittedOrder] = useState<OrderRequest | null>(null)
  useEffect(() => {
    api('/cart').then(data => setCart(data.items || [])).catch(error => { setMessage(error.message); setMessageType('error') })
    api('/users/me/addresses').then((data: AddressOption[]) => {
      setAddresses(data)
      const defaultAddress = data.find(address => address.is_default)
      if (defaultAddress) {
        setAddressId(defaultAddress.id)
        setName(defaultAddress.recipient_name)
        setPhone(defaultAddress.recipient_phone)
        setVillage(defaultAddress.village)
      }
    }).catch(error => { setMessage(error.message); setMessageType('error') })
  }, [])
  const place = async () => {
    if (pending) return
    setPending(true)
    setMessage('')
    setMessageType('')
    try {
      let orderRequest = submittedOrder
      let validated = quote
      if (!orderRequest) {
        await api('/users/me', { method: 'PATCH', body: JSON.stringify({ full_name: name, phone }) })
        let currentAddressId = addressId
        if (!currentAddressId) {
          const address = await api('/users/me/addresses', { method: 'POST', body: JSON.stringify({ recipient_name: name, recipient_phone: phone, village, is_default: true }) })
          currentAddressId = address.id
          setAddresses(current => [...current, { id: address.id, label: 'Home', recipient_name: name, recipient_phone: phone, village, is_default: true }])
        }
        if (!currentAddressId) throw new Error(t('newAddress'))
        setAddressId(currentAddressId)
        validated = await api(`/checkout/validate?address_id=${currentAddressId}`, { method: 'POST' })
        setQuote(validated)
        orderRequest = {
          address_id: currentAddressId,
          idempotency_key: idempotencyKey,
          items: cart.map(item => ({ product_id: item.product_id, quantity: item.quantity })),
        }
        setSubmittedOrder(orderRequest)
      }
      const order = await api('/checkout/place-order', { method: 'POST', body: JSON.stringify(orderRequest) })
      setQuote({ ...validated, ...order })
      setCart([])
      useStore.getState().setCart([], 0)
      setMessage(t('orderConfirmed', { orderNumber: order.order_number }))
      setMessageType('success')
    } catch (error: any) { setMessage(error.message); setMessageType('error') } finally { setPending(false) }
  }
  return <main><div className="page-title"><h1>{t('checkout')}</h1></div><div className="checkout-layout"><form className="form-card" onSubmit={e=>{e.preventDefault(); place()}}>{addresses.length > 0 && <label>{t('savedAddress')}<select disabled={pending || submittedOrder !== null} value={addressId ?? ''} onChange={event => { const selectedId = event.target.value ? Number(event.target.value) : null; const selected = addresses.find(address => address.id === selectedId); setAddressId(selectedId); setName(selected?.recipient_name || ''); setPhone(selected?.recipient_phone || ''); setVillage(selected?.village || '') }}><option value="">{t('newAddress')}</option>{addresses.map(address => <option value={address.id} key={address.id}>{address.label}: {address.village} — {address.recipient_name}</option>)}</select></label>}<label>{t('name')}<input required readOnly={pending || submittedOrder !== null} value={name} onChange={e=>{setAddressId(null);setName(e.target.value)}}/></label><label>{t('phone')}<input required readOnly={pending || submittedOrder !== null} value={phone} onChange={e=>{setAddressId(null);setPhone(e.target.value)}} placeholder="+91 98765 43210"/></label><label>{t('village')}<input required readOnly={pending || submittedOrder !== null} value={village} onChange={e=>{setAddressId(null);setVillage(e.target.value)}}/></label><button className="primary-button" type="submit" disabled={pending || !cart.length}>{pending ? t('processing') : t('order')}</button></form><aside className="payment-note"><strong>{t('delivery')}</strong><p>{t('manualPay')}</p>{quote && <p>{t('deliveryDate')}: {quote.delivery_date} ({quote.delivery_start_time}–{quote.delivery_end_time})<br/>{t('deliveryFee')}: ₹{(quote.delivery_fee_paise / 100).toFixed(2)}<br/>{t('total')}: ₹{(quote.total_paise / 100).toFixed(2)}</p>}</aside></div>{message && <div className={messageType === 'error' ? 'error-message' : 'notice'} role={messageType === 'error' ? 'alert' : 'status'}>{message}</div>}</main>
}

function AccountPage() {
  const { t, i18n } = useTranslation()
  const [orders, setOrders] = useState<any[]>([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const loadOrders = async () => {
    setLoading(true)
    setError('')
    try { setOrders(await api('/orders')) } catch (err: any) { setError(err.message) } finally { setLoading(false) }
  }
  useEffect(() => { void loadOrders() }, [])
  return <main><div className="page-title"><h1>{t('account')}</h1></div>{error && <div className="error-message" role="alert"><p>{error}</p><button className="primary-button" onClick={loadOrders}>{t('retry')}</button></div>}{loading && <p role="status">{t('loading')}</p>}{!loading && !error && orders.length === 0 && <div className="empty-state"><Package size={40}/><h2>{i18n.language === 'hi' ? 'अभी कोई ऑर्डर नहीं' : 'No orders yet'}</h2></div>}{!loading && !error && orders.length > 0 && <div className="admin-list">{orders.map(o => <div className="admin-row" key={o.id}><Package/><div><strong>{o.order_number}</strong><p>{t(`statuses.${o.status}`, { defaultValue: o.status })} • ₹{(o.total_paise/100).toFixed(2)}</p><small>{t(`paymentStatuses.${o.payment_status}`, { defaultValue: o.payment_status })}</small></div></div>)}</div>}</main>
}

function AdminPage() {
  const { t } = useTranslation()
  const [tab, setTab] = useState('dashboard')
  const [today, setToday] = useState<any>(null)
  const [deliveryError, setDeliveryError] = useState('')
  const [loadingToday, setLoadingToday] = useState(true)
  const [creatingBatch, setCreatingBatch] = useState(false)
  const refreshToday = async () => {
    setLoadingToday(true)
    setDeliveryError('')
    try { setToday(await api('/admin/delivery/today')) } catch (error: any) { setDeliveryError(error.message) } finally { setLoadingToday(false) }
  }
  useEffect(() => { void refreshToday() }, [])
  const createBatch = async () => {
    setCreatingBatch(true)
    setDeliveryError('')
    try {
      const deliveryDate = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date())
      await api('/admin/delivery/batches', { method: 'POST', body: JSON.stringify({ delivery_date: deliveryDate }) })
      await refreshToday()
    } catch (error: any) { setDeliveryError(error.message) } finally { setCreatingBatch(false) }
  }
  const tabTitle = tab === 'dashboard' ? t('adminTitle') : tab === 'delivery' ? t('deliveryMode') : t(tab)
  return <main><div className="admin-shell"><aside className="admin-sidebar"><strong>{t('adminTitle')}</strong><button className={tab==='dashboard'? 'active':''} onClick={()=>setTab('dashboard')}>Dashboard</button><button className={tab==='products'? 'active':''} onClick={()=>setTab('products')}>{t('products')}</button><button className={tab==='orders'? 'active':''} onClick={()=>setTab('orders')}>{t('orders')}</button><button className={tab==='inventory'? 'active':''} onClick={()=>setTab('inventory')}>{t('inventory')}</button><button className={tab==='delivery'? 'active':''} onClick={()=>setTab('delivery')}>{t('deliveryMode')}</button></aside><section className="admin-content"><h1>{tabTitle}</h1>{tab === 'dashboard' && <div className="stat-grid"><div><strong>—</strong><span>आज के ऑर्डर</span></div><div><strong>—</strong><span>कम स्टॉक</span></div><div><strong>₹0</strong><span>बकाया राशि</span></div></div>}{deliveryError && <p className="error-message" role="alert">{deliveryError}</p>}<button className="primary-button" onClick={createBatch} disabled={creatingBatch}>{creatingBatch ? t('loading') : 'आज की डिलीवरी बनाएँ'}</button>{loadingToday && <p role="status">{t('loading')}</p>}{today?.stops?.length ? <div className="delivery-stops">{today.stops.map((stop:any)=><article key={stop.order_id}><div><strong>{stop.sequence}. {stop.recipient}</strong><p>{stop.village} • {stop.landmark || ''}</p></div><a className="icon-button" href={`tel:${stop.phone}`}><Phone size={20}/><span>{stop.phone}</span></a><button disabled title={t('deliveryUnavailable')}>{t('delivered')}</button></article>)}</div> : !loadingToday && !deliveryError ? <div className="empty-state"><ClipboardCheck size={42}/><p>कोई डिलीवरी स्टॉप नहीं है</p></div> : null}</section></div></main>
}

export default function App() {
  return <BrowserRouter><Header/><Routes><Route path="/" element={<HomePage/>}/><Route path="/categories" element={<CategoriesPage/>}/><Route path="/categories/:slug" element={<CategoryPage/>}/><Route path="/products/:slug" element={<ProductPage/>}/><Route path="/cart" element={<CartPage/>}/><Route path="/login" element={<LoginPage/>}/><Route path="/verify-email" element={<LoginPage/>}/><Route path="/checkout" element={<ProtectedRoute role="customer"><CheckoutPage/></ProtectedRoute>}/><Route path="/account" element={<ProtectedRoute><AccountPage/></ProtectedRoute>}/><Route path="/account/orders" element={<ProtectedRoute><AccountPage/></ProtectedRoute>}/><Route path="/admin" element={<ProtectedRoute role="admin"><AdminPage/></ProtectedRoute>}/><Route path="/admin/*" element={<ProtectedRoute role="admin"><AdminPage/></ProtectedRoute>}/></Routes><BottomNav/></BrowserRouter>
}
