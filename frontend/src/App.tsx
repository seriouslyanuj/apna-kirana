import { useEffect, useMemo, useState } from 'react'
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

function CategoryArtwork({ category }: { category: { slug: string; image_url?: string | null; name_hi: string; name_en: string } }) {
  const [failed, setFailed] = useState(false)
  if (category.image_url && !failed) {
    return <img className="category-image" src={category.image_url} alt={category.name_hi || category.name_en} onError={() => setFailed(true)} />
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
  if (!response.ok) throw new Error(body.detail || 'Request failed')
  return body
}

function LanguageToggle() {
  const [locale, setLocale] = useState(i18n.language)
  const toggle = () => {
    const next = locale === 'hi' ? 'en' : 'hi'
    i18n.changeLanguage(next)
    localStorage.setItem('locale', next)
    setLocale(next)
  }
  return <button className="language-toggle" onClick={toggle} aria-label="Change language"><Languages size={18} /><span>{locale === 'hi' ? 'EN' : 'हिंदी'}</span></button>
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
  const [catalogueError, setCatalogueError] = useState('')
  useEffect(() => {
    api('/categories').then(setCategories).catch(() => setCatalogueError(t('loadingError')))
    api('/products').then(setProducts).catch(() => setCatalogueError(t('loadingError')))
  }, [t])
  const refreshCart = async () => { const data = await api('/cart'); useStore.getState().setCart(data.items || [], data.subtotal_paise || 0) }
  const addToCart = async (productId: number) => {
    try {
      const data = await api('/cart/items', { method: 'POST', body: JSON.stringify({ product_id: productId, quantity: 1 }) })
      if (data.guest_key) { localStorage.setItem('ak_guest', data.guest_key); useStore.setState({ guestKey: data.guest_key }) }
      await refreshCart()
      setAddedProductId(productId)
      window.setTimeout(() => setAddedProductId(current => current === productId ? null : current), 1400)
    } catch (error: any) { alert(error.message) }
  }
  const featured = categories.filter(c => c.is_featured).slice(0, 8)
  const visible = useMemo(() => search ? products.filter(p => `${p.name_en} ${p.name_hi}`.toLowerCase().includes(search.toLowerCase())) : products, [products, search])
  return <main>
    <section className="search-wrap"><Search size={20}/><input value={search} onChange={e=>setSearch(e.target.value)} placeholder={t('search')}/></section>
    <section className="hero-card"><div><span className="eyebrow">अपना किराना • {t('delivery')}</span><h1>{t('tagline')}</h1><p>{i18n.language === 'hi' ? 'ग्रामीण परिवारों के लिए रोज़मर्रा का सामान, अब आसान ऑर्डर।' : 'Daily essentials for village homes, now easy to order.'}</p></div><div className="hero-illustration" aria-hidden="true">🛍️</div></section>
    <section><div className="section-heading"><h2>{t('categories')}</h2><Link to="/categories">{t('viewAll')} →</Link></div><div className="category-grid">{featured.map(c => <Link className="category-card" to={`/categories/${c.slug}`} key={c.id}><div className="category-art"><CategoryArtwork category={c}/></div><span>{i18n.language === 'hi' ? c.name_hi : c.name_en}</span></Link>)}</div></section>
    <section><div className="section-heading"><h2>{i18n.language === 'hi' ? 'आज के लोकप्रिय सामान' : 'Popular today'}</h2></div>{catalogueError && <p className="error-message" role="alert">{catalogueError}</p>}<div className="product-grid">{visible.map(p => <article className="product-card" key={p.id}><Link to={`/products/${p.slug}`} className="product-image" aria-label={i18n.language === 'hi' ? p.name_hi : p.name_en}>{p.image_url ? <img loading="lazy" src={p.image_url} alt={p.name_hi}/> : <span>🛒</span>}</Link><div className="product-copy"><h3><Link to={`/products/${p.slug}`}>{i18n.language === 'hi' ? p.name_hi : p.name_en}</Link></h3><p>{p.pack_size} {p.unit}</p><strong>₹{(p.price_paise/100).toFixed(2)}</strong><small>{p.stock} {t('stock')}</small></div><button className="add-button" onClick={()=>addToCart(p.id)} aria-live="polite" disabled={p.stock < 1}><Plus size={17}/>{addedProductId === p.id ? (i18n.language === 'hi' ? 'जुड़ गया' : 'Added') : t('add')}</button></article>)}</div></section>
  </main>
}

function CategoriesPage() {
  const { i18n } = useTranslation()
  const [categories, setCategories] = useState<any[]>([])
  const [search, setSearch] = useState('')
  const [error, setError] = useState('')
  useEffect(() => { api('/categories').then(setCategories).catch(() => setError(i18n.language === 'hi' ? 'श्रेणियाँ लोड नहीं हो सकीं।' : 'Could not load categories.')) }, [i18n.language])
  const visible = categories.filter(c => `${c.name_en} ${c.name_hi}`.toLowerCase().includes(search.toLowerCase()))
  return <main><div className="page-title"><h1>{i18n.language === 'hi' ? 'सभी श्रेणियाँ' : 'All categories'}</h1></div><section className="search-wrap"><Search size={20}/><input aria-label={i18n.language === 'hi' ? 'श्रेणियाँ खोजें' : 'Search categories'} value={search} onChange={event => setSearch(event.target.value)} placeholder={i18n.language === 'hi' ? 'श्रेणियाँ खोजें' : 'Search categories'}/></section>{error && <p className="error-message" role="alert">{error}</p>}<div className="category-directory">{visible.map(c => <Link to={`/categories/${c.slug}`} className="directory-card" key={c.id}><div className="directory-art"><CategoryArtwork category={c}/></div><strong>{i18n.language === 'hi' ? c.name_hi : c.name_en}</strong></Link>)}</div></main>
}

function CategoryPage() {
  const { i18n, t } = useTranslation()
  const { slug } = useParams()
  const [products, setProducts] = useState<any[]>([])
  const [error, setError] = useState('')
  useEffect(() => { api(`/products?category=${encodeURIComponent(slug || '')}`).then(setProducts).catch(err => setError(err.message)) }, [slug])
  const add = async (productId: number) => {
    try {
      const data = await api('/cart/items', { method: 'POST', body: JSON.stringify({ product_id: productId, quantity: 1 }) })
      if (data.guest_key) { localStorage.setItem('ak_guest', data.guest_key); useStore.setState({ guestKey: data.guest_key }) }
    } catch (err: any) { setError(err.message) }
  }
  return <main><Link className="back-link" to="/categories"><ArrowLeft size={18}/>{t('categories')}</Link>{error && <p className="error-message" role="alert">{error}</p>}<div className="product-grid">{products.map(p => <article className="product-card" key={p.id}><Link to={`/products/${p.slug}`} className="product-image">{p.image_url ? <img loading="lazy" src={p.image_url} alt={p.name_hi}/> : <span>🛒</span>}</Link><div className="product-copy"><h3><Link to={`/products/${p.slug}`}>{i18n.language === 'hi' ? p.name_hi : p.name_en}</Link></h3><p>{p.pack_size} {p.unit}</p><strong>₹{(p.price_paise/100).toFixed(2)}</strong><small>{p.stock} {t('stock')}</small></div><button className="add-button" onClick={()=>add(p.id)} disabled={p.stock < 1}><Plus size={17}/>{t('add')}</button></article>)}</div></main>
}

function ProductPage() {
  const { i18n, t } = useTranslation()
  const { slug } = useParams()
  const [product, setProduct] = useState<any>(null)
  const [error, setError] = useState('')
  useEffect(() => { api(`/products/${encodeURIComponent(slug || '')}`).then(setProduct).catch(err => setError(err.message)) }, [slug])
  const add = async () => {
    if (!product) return
    try {
      const data = await api('/cart/items', { method: 'POST', body: JSON.stringify({ product_id: product.id, quantity: 1 }) })
      if (data.guest_key) { localStorage.setItem('ak_guest', data.guest_key); useStore.setState({ guestKey: data.guest_key }) }
    } catch (err: any) { setError(err.message) }
  }
  if (error) return <main><p className="error-message" role="alert">{error}</p><Link className="back-link" to="/">{t('home')}</Link></main>
  if (!product) return <main><div className="empty-state" aria-live="polite">Loading…</div></main>
  return <main><div className="product-detail"><div className="product-detail-image">{product.image_url ? <img src={product.image_url} alt={product.name_hi}/> : <span>🛒</span>}</div><div><h1>{i18n.language === 'hi' ? product.name_hi : product.name_en}</h1><p>{product.pack_size} {product.unit}</p><strong>₹{(product.price_paise/100).toFixed(2)}</strong><p>{i18n.language === 'hi' ? product.description_hi : product.description_en}</p><p>{product.stock} {t('stock')}</p><button className="primary-button" disabled={product.stock < 1} onClick={add}>{t('add')}</button></div></div></main>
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
  return <main><div className="page-title"><h1>{t('cart')}</h1></div>{error && <div className="error-message" role="alert">{error}</div>}{items.length === 0 ? <div className="empty-state"><ShoppingCart size={48}/><h2>{t('empty')}</h2><Link className="primary-button" to="/">{t('addProduct')}</Link></div> : <><div className="cart-list">{items.map((item: CartItem) => { const name = i18n.language === 'hi' ? item.name_hi || item.name : item.name_en || item.name; return <div className="cart-row" key={item.id}><div className="cart-thumb">🛒</div><div><strong>{name}</strong><p>₹{(item.price_paise/100).toFixed(2)}</p></div><div className="quantity"><button aria-label={`Decrease ${name}`} onClick={()=>changeQuantity(item,item.quantity-1)}><Minus size={16}/></button><span>{item.quantity}</span><button aria-label={`Increase ${name}`} onClick={()=>changeQuantity(item,item.quantity+1)} disabled={item.quantity >= item.available}><Plus size={16}/></button></div></div>})}</div><div className="cart-summary"><div><span>Subtotal</span><strong>₹{((cart.subtotal_paise||0)/100).toFixed(2)}</strong></div><button className="primary-button" onClick={()=>navigate(session === 'authenticated' ? '/checkout' : '/login')}>{t('checkout')}</button></div></>}</main>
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
  const submit = async (event: React.FormEvent) => {
    event.preventDefault()
    try { const data = await api('/auth/dev-login', { method: 'POST', body: JSON.stringify({ email, guest_key: useStore.getState().guestKey }) }); useStore.getState().setSession(); localStorage.removeItem('ak_guest'); useStore.setState({ guestKey: '' }); navigate(data.user.role === 'admin' ? '/admin' : '/checkout') } catch (error: any) { alert(error.message) }
  }
  return <main className="auth-layout"><form className="auth-card" onSubmit={submit}><h1>{t('login')}</h1><label>{t('email')}<input type="email" required value={email} onChange={e=>setEmail(e.target.value)}/></label><button className="primary-button" type="submit">{t('login')}</button><p className="demo-note">Local development sign-in only. Production authentication is not yet configured.</p></form></main>
}

function CheckoutPage() {
  const { t } = useTranslation()
  const [cart, setCart] = useState<CartItem[]>([])
  const [addressId, setAddressId] = useState<number | null>(null)
  const [quote, setQuote] = useState<any>(null)
  const [phone, setPhone] = useState('')
  const [name, setName] = useState('')
  const [village, setVillage] = useState('')
  const [message, setMessage] = useState('')
  const [pending, setPending] = useState(false)
  const [idempotencyKey] = useState(() => crypto.randomUUID())
  useEffect(() => { api('/cart').then(data => setCart(data.items || [])).catch(error => setMessage(error.message)) }, [])
  const place = async () => {
    if (pending) return
    setPending(true)
    try {
      await api('/users/me', { method: 'PATCH', body: JSON.stringify({ full_name: name, phone }) })
      const currentAddressId = addressId ?? (await api('/users/me/addresses', { method: 'POST', body: JSON.stringify({ recipient_name: name, recipient_phone: phone, village, is_default: true }) })).id
      setAddressId(currentAddressId)
      const items = cart.map(item => ({ product_id: item.product_id, quantity: item.quantity }))
      const validated = await api(`/checkout/validate?address_id=${currentAddressId}`, { method: 'POST' })
      setQuote(validated)
      const order = await api('/checkout/place-order', { method: 'POST', body: JSON.stringify({ address_id: currentAddressId, idempotency_key: idempotencyKey, items }) })
      setMessage(`Order confirmed: ${order.order_number}`)
    } catch (error: any) { setMessage(error.message) } finally { setPending(false) }
  }
  return <main><div className="page-title"><h1>{t('checkout')}</h1></div><div className="checkout-layout"><form className="form-card" onSubmit={e=>{e.preventDefault(); place()}}><label>{t('name')}<input required value={name} onChange={e=>setName(e.target.value)}/></label><label>{t('phone')}<input required value={phone} onChange={e=>setPhone(e.target.value)} placeholder="+91 98765 43210"/></label><label>Village / गाँव<input required value={village} onChange={e=>setVillage(e.target.value)}/></label><button className="primary-button" type="submit" disabled={pending || !cart.length}>{pending ? '…' : t('order')}</button></form><aside className="payment-note"><strong>{t('delivery')}</strong><p>{t('manualPay')}</p>{quote && <p>Delivery: {quote.delivery_date} ({quote.delivery_start_time}–{quote.delivery_end_time})<br/>Delivery fee: ₹{(quote.delivery_fee_paise / 100).toFixed(2)}<br/>Total: ₹{(quote.total_paise / 100).toFixed(2)}</p>}</aside></div>{message && <div className="notice" role="status">{message}</div>}</main>
}

function AccountPage() {
  const { t, i18n } = useTranslation()
  const [orders, setOrders] = useState<any[]>([])
  const [error, setError] = useState('')
  useEffect(() => { api('/orders').then(setOrders).catch(err => setError(err.message)) }, [])
  return <main><div className="page-title"><h1>{t('account')}</h1></div>{error && <p className="error-message" role="alert">{error}</p>}{orders.length === 0 && !error ? <div className="empty-state"><Package size={40}/><h2>{i18n.language === 'hi' ? 'अभी कोई ऑर्डर नहीं' : 'No orders yet'}</h2></div> : <div className="admin-list">{orders.map(o => <div className="admin-row" key={o.id}><Package/><div><strong>{o.order_number}</strong><p>{t(`statuses.${o.status}`, { defaultValue: o.status })} • ₹{(o.total_paise/100).toFixed(2)}</p><small>{o.payment_status}</small></div></div>)}</div>}</main>
}

function AdminPage() {
  const { t } = useTranslation()
  const [tab, setTab] = useState('dashboard')
  const [today, setToday] = useState<any>(null)
  useEffect(() => { api('/admin/delivery/today').then(setToday).catch(() => {}) }, [])
  const createBatch = async () => { try { await api('/admin/delivery/batches', { method: 'POST', body: JSON.stringify({ delivery_date: new Date().toISOString().slice(0,10) }) }); location.reload() } catch (error: any) { alert(error.message) } }
  const tabTitle = tab === 'dashboard' ? t('adminTitle') : tab === 'delivery' ? t('deliveryMode') : t(tab)
  return <main><div className="admin-shell"><aside className="admin-sidebar"><strong>{t('adminTitle')}</strong><button className={tab==='dashboard'? 'active':''} onClick={()=>setTab('dashboard')}>Dashboard</button><button className={tab==='products'? 'active':''} onClick={()=>setTab('products')}>{t('products')}</button><button className={tab==='orders'? 'active':''} onClick={()=>setTab('orders')}>{t('orders')}</button><button className={tab==='inventory'? 'active':''} onClick={()=>setTab('inventory')}>{t('inventory')}</button><button className={tab==='delivery'? 'active':''} onClick={()=>setTab('delivery')}>{t('deliveryMode')}</button></aside><section className="admin-content"><h1>{tabTitle}</h1>{tab === 'dashboard' && <div className="stat-grid"><div><strong>—</strong><span>आज के ऑर्डर</span></div><div><strong>—</strong><span>कम स्टॉक</span></div><div><strong>₹0</strong><span>बकाया राशि</span></div></div>}<button className="primary-button" onClick={createBatch}>आज की डिलीवरी बनाएँ</button>{today?.stops?.length ? <div className="delivery-stops">{today.stops.map((stop:any)=><article key={stop.order_id}><div><strong>{stop.sequence}. {stop.recipient}</strong><p>{stop.village} • {stop.landmark || ''}</p></div><a className="icon-button" href={`tel:${stop.phone}`}><Phone size={20}/><span>{stop.phone}</span></a><button>{t('delivered')}</button></article>)}</div> : <div className="empty-state"><ClipboardCheck size={42}/><p>कोई डिलीवरी स्टॉप नहीं है</p></div>}</section></div></main>
}

export default function App() {
  return <BrowserRouter><Header/><Routes><Route path="/" element={<HomePage/>}/><Route path="/categories" element={<CategoriesPage/>}/><Route path="/categories/:slug" element={<CategoryPage/>}/><Route path="/products/:slug" element={<ProductPage/>}/><Route path="/cart" element={<CartPage/>}/><Route path="/login" element={<LoginPage/>}/><Route path="/verify-email" element={<LoginPage/>}/><Route path="/checkout" element={<ProtectedRoute role="customer"><CheckoutPage/></ProtectedRoute>}/><Route path="/account" element={<ProtectedRoute><AccountPage/></ProtectedRoute>}/><Route path="/account/orders" element={<ProtectedRoute><AccountPage/></ProtectedRoute>}/><Route path="/admin" element={<ProtectedRoute role="admin"><AdminPage/></ProtectedRoute>}/><Route path="/admin/*" element={<ProtectedRoute role="admin"><AdminPage/></ProtectedRoute>}/></Routes><BottomNav/></BrowserRouter>
}
