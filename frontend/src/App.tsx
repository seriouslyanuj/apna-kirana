import { lazy, Suspense, useEffect, useId, useRef, useState } from 'react'
import { BrowserRouter, Link, Navigate, NavLink, Route, Routes, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { Search, ShoppingCart, User, Home, Grid3X3, Package, Plus, Minus, ArrowLeft, Languages } from 'lucide-react'
import i18n from 'i18next'
import { initReactI18next, useTranslation } from 'react-i18next'
import { create } from 'zustand'
import { AdminPortal } from './AdminPortal'
import { OwnerPortal } from './OwnerPortal'
import './App.css'

const AddressMap = lazy(() => import('./AddressMap'))
const tileUrl = import.meta.env.VITE_APNA_MAP_TILE_URL

const translations = {
  hi: { translation: {
    brand: 'अपना किराना', tagline: 'आपकी अपनी दुकान, अब आपके फोन पर।', search: 'सामान खोजें',
    categories: 'सभी श्रेणियाँ', viewAll: 'सभी श्रेणियाँ देखें', home: 'होम', cart: 'कार्ट',
    account: 'खाता', admin: 'मालिक', add: 'जोड़ें', checkout: 'चेकआउट', order: 'ऑर्डर करें',
    login: 'लॉगिन', email: 'ईमेल', phone: 'मोबाइल नंबर', name: 'पूरा नाम',
    delivery: 'डिलीवरी', manualPay: 'अभी ऑनलाइन भुगतान की ज़रूरत नहीं है। दुकान से फोन पर या डिलीवरी के समय भुगतान कर सकते हैं।',
    empty: 'आपका कार्ट खाली है', addProduct: 'सामान जोड़ें', stock: 'स्टॉक उपलब्ध',
    adminTitle: 'प्रशासन', shopkeeperTitle: 'दुकान प्रबंधन', products: 'सामान', orders: 'ऑर्डर', inventory: 'स्टॉक',
    deliveryMode: 'डिलीवरी मोड', delivered: 'डिलीवरी पूरी', create: 'नया सामान जोड़ें',
    orderHistory: 'मेरे ऑर्डर', loadingError: 'सामान लोड नहीं हो सका। फिर से कोशिश करें।',
    accountDetails: 'खाते की जानकारी', signOut: 'साइन आउट करें', signOutFailed: 'साइन आउट नहीं हो सका। फिर से कोशिश करें।',
    accountLoadFailed: 'खाते की जानकारी नहीं मिली।', phoneUnverified: 'सत्यापित नहीं',
    loading: 'लोड हो रहा है…', noResults: 'कोई सामान नहीं मिला।', retry: 'फिर से कोशिश करें',
    deliveryUnavailable: 'डिलीवरी पूरी करने की सुविधा अभी उपलब्ध नहीं है।',
    processing: 'प्रक्रिया जारी है…', deliveryDate: 'डिलीवरी की तारीख', deliveryFee: 'डिलीवरी शुल्क', total: 'कुल',
    savedAddress: 'सहेजा हुआ पता', newAddress: 'नया पता', village: 'गाँव', subtotal: 'उप-कुल',
    orderConfirmed: 'ऑर्डर पक्का हुआ: {{orderNumber}}', decrease: '{{name}} की संख्या घटाएँ', increase: '{{name}} की संख्या बढ़ाएँ',
    googleLogin: 'Google से साइन इन करें', googleFailed: 'Google साइन इन पूरा नहीं हुआ। फिर से कोशिश करें।',
    googleAccount: 'इस ईमेल का खाता पहले से मौजूद है। अपना मूल साइन-इन तरीका इस्तेमाल करें।',
    loginUnavailable: 'साइन इन अभी उपलब्ध नहीं है।', demoLogin: 'स्थानीय टेस्ट लॉगिन',
    paymentStatuses: { PENDING: 'बाकी', PAID: 'भुगतान हुआ', PARTIALLY_PAID: 'आंशिक भुगतान', REFUNDED: 'राशि लौटाई गई', PARTIALLY_REFUNDED: 'आंशिक राशि लौटाई गई' },
    noCategories: 'कोई श्रेणी नहीं मिली।', noProducts: 'इस श्रेणी में कोई सामान उपलब्ध नहीं है।',
    navigation: 'मुख्य नेविगेशन', cartCount: 'कार्ट, {{count}} सामान', notFound: 'यह पेज नहीं मिला',
    cartLoadFailed: 'कार्ट लोड नहीं हो सका।', changeLanguage: 'भाषा बदलें',
    reviewOrder: 'ऑर्डर की समीक्षा करें', editAddress: 'पता बदलें', landmark: 'पास की पहचान', pinCode: 'पिन कोड',
    instructions: 'डिलीवरी के निर्देश', useLocation: 'मेरी लोकेशन जोड़ें', removeLocation: 'लोकेशन हटाएँ',
    locationAdded: 'लोकेशन जोड़ दी गई है।', locationFailed: 'लोकेशन नहीं मिली। आप पता और पास की पहचान भर सकते हैं।',
    receipt: 'ऑर्डर रसीद', reviewAgain: 'कार्ट और डिलीवरी की जानकारी की दोबारा समीक्षा करें।',
    receivedAmount: 'प्राप्त राशि', refundedAmount: 'लौटाई गई राशि', adjustedTotal: 'रिफंड के बाद कुल', outstandingAmount: 'बाकी राशि',
    retryPlacement: 'ऑर्डर की पुष्टि नहीं मिली। उसी ऑर्डर को सुरक्षित तरीके से फिर जाँचें।',
    editProfile: 'प्रोफ़ाइल बदलें', save: 'सहेजें', saved: 'सहेज दिया गया।', savedAddresses: 'सहेजे हुए पते',
    defaultAddress: 'मुख्य पता', removeAddress: 'पता हटाएँ', confirmRemoveAddress: 'यह पता हटाएँ?',
    more: 'और देखें', previous: 'पिछला पेज', page: 'पेज {{number}}', outOfStock: 'स्टॉक में नहीं',
    storeHours: 'दुकान का समय', orderCutoff: 'ऑर्डर का अंतिम समय', contactShop: 'दुकान को कॉल करें',
    ordersPaused: 'अभी ऑनलाइन ऑर्डर बंद हैं।', searchCategories: 'श्रेणियाँ खोजें', popular: 'आज के लोकप्रिय सामान',
    reorder: 'सामान फिर कार्ट में जोड़ें', cancelOrder: 'ऑर्डर रद्द करें', confirmCancel: 'यह ऑर्डर रद्द करें?',
    emailCode: 'ईमेल का छह अंकों वाला कोड', sendCode: 'ईमेल पर कोड भेजें', verifyCode: 'कोड सत्यापित करें',
    emailHelp: 'अगर ईमेल साइन-इन उपलब्ध है, तो कोड आपके इनबॉक्स में आएगा।', invalidCode: 'कोड अमान्य है या उसकी समय-सीमा खत्म हो गई है।',
    choosePin: 'मानचित्र पर जगह चुनें', hideMap: 'मानचित्र बंद करें', mapHelp: 'डिलीवरी की जगह पर टैप करें। आप लिखकर भी पता दे सकते हैं।',
    statuses: { PLACED: 'ऑर्डर मिला', CONFIRMED: 'ऑर्डर पक्का', PACKING: 'पैक हो रहा है', READY_FOR_DELIVERY: 'डिलीवरी के लिए तैयार', OUT_FOR_DELIVERY: 'रास्ते में', DELIVERED: 'डिलीवर हुआ', CANCELLED: 'रद्द', DELIVERY_FAILED: 'डिलीवरी नहीं हुई', RESCHEDULED: 'फिर से तय' }
  }},
  en: { translation: {
    brand: 'Apna Kirana', tagline: 'Your own shop, now in your phone.', search: 'Search products',
    categories: 'All categories', viewAll: 'View all categories', home: 'Home', cart: 'Cart',
    account: 'Account', admin: 'Owner', add: 'Add', checkout: 'Checkout', order: 'Place order',
    login: 'Login', email: 'Email', phone: 'Mobile number', name: 'Full name',
    delivery: 'Delivery', manualPay: 'No online payment is required now. The shopkeeper may call or collect payment at delivery.',
    empty: 'Your cart is empty', addProduct: 'Add products', stock: 'in stock',
    adminTitle: 'Administration', shopkeeperTitle: 'Store management', products: 'Products', orders: 'Orders', inventory: 'Inventory',
    deliveryMode: 'Delivery mode', delivered: 'Mark delivered', create: 'Add product',
    orderHistory: 'My orders', loadingError: 'Could not load products. Please try again.',
    accountDetails: 'Account details', signOut: 'Sign out', signOutFailed: 'Could not sign out. Please try again.',
    accountLoadFailed: 'Could not load account details.', phoneUnverified: 'Unverified',
    loading: 'Loading…', noResults: 'No matching products found.', retry: 'Try again',
    deliveryUnavailable: 'Delivery completion is not available yet.',
    processing: 'Processing…', deliveryDate: 'Delivery date', deliveryFee: 'Delivery fee', total: 'Total',
    savedAddress: 'Saved address', newAddress: 'New address', village: 'Village', subtotal: 'Subtotal',
    orderConfirmed: 'Order confirmed: {{orderNumber}}', decrease: 'Decrease {{name}}', increase: 'Increase {{name}}',
    googleLogin: 'Sign in with Google', googleFailed: 'Google sign-in could not be completed. Please try again.',
    googleAccount: 'An account already uses this email. Use your original sign-in method.',
    loginUnavailable: 'Sign-in is currently unavailable.', demoLogin: 'Local test login',
    paymentStatuses: { PENDING: 'Pending', PAID: 'Paid', PARTIALLY_PAID: 'Partially paid', REFUNDED: 'Refunded', PARTIALLY_REFUNDED: 'Partially refunded' },
    noCategories: 'No matching categories found.', noProducts: 'No products are available in this category.',
    navigation: 'Main navigation', cartCount_one: 'Cart, {{count}} item', cartCount_other: 'Cart, {{count}} items',
    notFound: 'Page not found', cartLoadFailed: 'Could not load your cart.', changeLanguage: 'Change language',
    reviewOrder: 'Review order', editAddress: 'Edit address', landmark: 'Nearby landmark', pinCode: 'PIN code',
    instructions: 'Delivery instructions', useLocation: 'Add my location', removeLocation: 'Remove location',
    locationAdded: 'Location added.', locationFailed: 'Location is unavailable. You can enter your address and a landmark.',
    receipt: 'Order receipt', reviewAgain: 'Review your cart and delivery details again.',
    receivedAmount: 'Amount received', refundedAmount: 'Amount refunded', adjustedTotal: 'Adjusted total', outstandingAmount: 'Amount due',
    retryPlacement: 'We could not confirm the order. Retry to check the same order safely.',
    editProfile: 'Edit profile', save: 'Save', saved: 'Saved.', savedAddresses: 'Saved addresses',
    defaultAddress: 'Default address', removeAddress: 'Remove address', confirmRemoveAddress: 'Remove this saved address?',
    more: 'Next page', previous: 'Previous page', page: 'Page {{number}}', outOfStock: 'Out of stock',
    storeHours: 'Shop hours', orderCutoff: 'Order cutoff', contactShop: 'Call the shop',
    ordersPaused: 'Online ordering is paused.', searchCategories: 'Search categories', popular: 'Popular today',
    reorder: 'Add items to cart again', cancelOrder: 'Cancel order', confirmCancel: 'Cancel this order?',
    emailCode: 'Six-digit email code', sendCode: 'Send email code', verifyCode: 'Verify code',
    emailHelp: 'If email sign-in is available, the code will arrive in your inbox.', invalidCode: 'The code is invalid or has expired.',
    choosePin: 'Choose a point on the map', hideMap: 'Close map', mapHelp: 'Tap the delivery location on the map. You can also enter the address by hand.',
    statuses: { PLACED: 'Placed', CONFIRMED: 'Confirmed', PACKING: 'Packing', READY_FOR_DELIVERY: 'Ready for delivery', OUT_FOR_DELIVERY: 'Out for delivery', DELIVERED: 'Delivered', CANCELLED: 'Cancelled', DELIVERY_FAILED: 'Delivery failed', RESCHEDULED: 'Rescheduled' }
  }}
}

// Crop positions in the original 5 × 5 Figma illustration sheet (node 17:721).
const illustratedCategories = [
  'grains', 'oils', 'spices', 'basics', 'essentials', 'dairy', 'snacks', 'beverages', 'instant-food', 'beauty',
  'personal-care', 'hair-skin', 'home-cleaning', 'toilet-cleaning', 'laundry', 'dishwashing', 'baby-care',
  'pooja', 'dry-fruits', 'produce', 'stationery', 'other',
]
const illustrationOffsets = ['-2.08%', '-106.25%', '-210.42%', '-314.58%', '-418.75%']

function CategoryArtwork({ category }: { category: { slug: string; image_url?: string | null } }) {
  const index = illustratedCategories.indexOf(category.slug)
  const fallback = index < 0 ? <Grid3X3 aria-hidden="true" /> : (
    <span className="category-illustration" aria-hidden="true">
      <img src="/category-illustrations.jpg" loading="lazy" alt="" style={{ left: illustrationOffsets[index % 5], top: illustrationOffsets[Math.floor(index / 5)] }} />
    </span>
  )
  return <ImageWithFallback key={category.image_url} src={category.image_url} alt="" className="category-image" lazy fallback={fallback} />
}

function ImageWithFallback({ src, alt, className, lazy, fallback }: { src?: string | null; alt: string; className?: string; lazy?: boolean; fallback: React.ReactNode }) {
  const [failed, setFailed] = useState(false)
  if (!src || failed) return fallback
  return <img className={className} src={src} alt={alt} loading={lazy ? 'lazy' : undefined} onError={() => setFailed(true)} />
}

function ProductArtwork({ src, alt = '', lazy }: { src?: string | null; alt?: string; lazy?: boolean }) {
  return <ImageWithFallback key={src} src={src} alt={alt} lazy={lazy} fallback={<ShoppingCart className="product-placeholder" aria-hidden="true" />} />
}

const savedLanguage = localStorage.getItem('locale') === 'en' ? 'en' : 'hi'
document.documentElement.lang = savedLanguage
i18n.use(initReactI18next).init({
  resources: translations,
  lng: savedLanguage,
  fallbackLng: 'en',
  interpolation: { escapeValue: false },
})

type CartItem = { id: number; product_id: number; slug?: string; name: string; name_en?: string; name_hi?: string; quantity: number; price_paise: number; available: number; image_url?: string | null }
type QuotedItem = { product_id: number; name_en: string; name_hi: string; quantity: number; price_paise: number }
type AddressDraft = { recipient_name: string; recipient_phone: string; village: string; landmark: string | null; pin_code: string | null; instructions: string | null; latitude: number | null; longitude: number | null }
type AddressOption = AddressDraft & { id: number; label: string; is_default: boolean }
type Quote = { subtotal_paise: number; delivery_fee_paise: number; total_paise: number; delivery_date: string; delivery_start_time: string; delivery_end_time: string; unit_prices?: Record<number, number> }
type OrderRequest = { address_id: number; idempotency_key: string; items: { product_id: number; quantity: number }[]; expected_quote: Quote }
type OrderResult = Omit<Quote, 'delivery_date' | 'delivery_start_time' | 'delivery_end_time'> & { id: number; order_number: string; status: string; delivery_date: string | null; delivery_start_time: string | null; delivery_end_time: string | null }
type OrderBalance = { adjusted_total_paise: number; received_paise: number; refunded_paise: number; outstanding_paise: number }
type AccountRole = 'customer' | 'shopkeeper' | 'admin'
type AccountDetails = { id?: number; name: string | null; email: string | null; phone: string | null; phone_verified: boolean; role: AccountRole }
type Session = { status: 'authenticated'; account: AccountDetails } | { status: 'loading' | 'anonymous' | 'unavailable' }
const staffPortals = {
  admin: { path: '/admin', label: 'adminTitle' },
  shopkeeper: { path: '/shopkeeper', label: 'shopkeeperTitle' },
} as const

function canUseCart(session: Session) {
  return session.status === 'anonymous' || (session.status === 'authenticated' && session.account.role === 'customer')
}

function accountDestination(role: AccountRole, customerPath = '/account') {
  return role === 'customer' ? customerPath : staffPortals[role].path
}

type CartStatus = 'loading' | 'ready' | 'error'
type StoreState = { session: Session; guestKey: string; cart: CartItem[]; subtotal: number; cartStatus: CartStatus; setCart: (items: CartItem[], subtotal: number) => void }
const useStore = create<StoreState>((set) => ({
  session: { status: 'loading' },
  guestKey: localStorage.getItem('ak_guest') || '',
  cart: [],
  subtotal: 0,
  cartStatus: 'loading',
  setCart: (cart, subtotal) => set({ cart, subtotal, cartStatus: 'ready' }),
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

class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

function clearSession() {
  useStore.setState({ session: { status: 'anonymous' }, cart: [], subtotal: 0, cartStatus: 'loading' })
}

const api = async (path: string, options: RequestInit = {}) => {
  const guestKey = useStore.getState().guestKey
  const headers = new Headers(options.headers)
  if (!(options.body instanceof FormData)) headers.set('Content-Type', 'application/json')
  if (guestKey) headers.set('X-Guest-Key', guestKey)
  const method = (options.method || 'GET').toUpperCase()
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    const csrf = document.cookie.split('; ').find(cookie => cookie.startsWith('ak_csrf='))?.split('=').slice(1).join('=')
    if (csrf) headers.set('X-CSRF-Token', decodeURIComponent(csrf))
  }
  const response = await fetch(`/api/v1${path}`, { ...options, headers, credentials: 'include' })
  const body = await response.json().catch(() => ({}))
  if (!response.ok) {
    if (response.status === 401 && useStore.getState().session.status === 'authenticated') clearSession()
    throw new ApiError(response.status, apiErrorMessage(body.detail))
  }
  return body
}

const shopkeeperApi = (path: string, options?: RequestInit) => api(path.replace(/^\/admin\//, '/shopkeeper/'), options)

function setAccount(account: AccountDetails) {
  const mergeCompleted = account.role === 'customer' && Boolean(useStore.getState().guestKey)
  if (mergeCompleted) localStorage.removeItem('ak_guest')
  useStore.setState(state => ({
    session: { status: 'authenticated', account },
    guestKey: mergeCompleted ? '' : state.guestKey,
    ...(account.role !== 'customer' && { cart: [], subtotal: 0, cartStatus: 'loading' }),
  }))
}

async function loadSession(signal?: AbortSignal) {
  try {
    const account: AccountDetails = await api('/auth/me', { signal, cache: 'no-store' })
    if (!signal?.aborted) setAccount(account)
  } catch (error) {
    if (signal?.aborted) return
    if (error instanceof ApiError && error.status === 401) clearSession()
    else useStore.setState({ session: { status: 'unavailable' } })
  }
}

let cartRequest = 0
async function refreshCart(signal?: AbortSignal) {
  const request = ++cartRequest
  const { session, guestKey } = useStore.getState()
  const current = () => !signal?.aborted && request === cartRequest && useStore.getState().session === session && useStore.getState().guestKey === guestKey
  try {
    const data = await api('/cart', { signal, cache: 'no-store' })
    if (current()) useStore.getState().setCart(data.items || [], data.subtotal_paise || 0)
  } catch {
    if (current()) useStore.setState({ cartStatus: 'error' })
  }
}

async function addCartProduct(productId: number) {
  const data = await api('/cart/items', { method: 'POST', body: JSON.stringify({ product_id: productId, quantity: 1 }) })
  if (data.guest_key) {
    localStorage.setItem('ak_guest', data.guest_key)
    useStore.setState({ guestKey: data.guest_key })
  }
  await refreshCart()
}

async function setCartItemQuantity(item: CartItem, quantity: number) {
  if (quantity < 1) await api(`/cart/items/${item.id}`, { method: 'DELETE' })
  else await api(`/cart/items/${item.id}`, { method: 'PATCH', body: JSON.stringify({ quantity }) })
  await refreshCart()
}

function LanguageToggle() {
  const { t, i18n } = useTranslation()
  const locale = i18n.language
  const toggle = () => {
    const next = locale === 'hi' ? 'en' : 'hi'
    i18n.changeLanguage(next)
    localStorage.setItem('locale', next)
  }
  return <button className="language-toggle" onClick={toggle} aria-label={t('changeLanguage')}><Languages size={18} aria-hidden="true" /><span lang={locale === 'hi' ? 'en' : 'hi'}>{locale === 'hi' ? 'EN' : 'हिंदी'}</span></button>
}

function Header() {
  const { t } = useTranslation()
  const cart = useStore(s => s.cart)
  const cartStatus = useStore(s => s.cartStatus)
  const cartAvailable = useStore(s => canUseCart(s.session))
  const count = cart.reduce((total, item) => total + item.quantity, 0)
  return (
    <header className="app-header">
      <Link className="brand" to="/"><span className="brand-mark" aria-hidden="true">अ</span><span><strong>{t('brand')}</strong><small>{t('tagline')}</small></span></Link>
      <div className="header-actions">
        {cartAvailable && <NavLink className="icon-button desktop-cart" to="/cart" aria-label={cartStatus === 'ready' ? t('cartCount', { count }) : t('cart')}>
          <ShoppingCart size={20} aria-hidden="true" /><span>{t('cart')}</span>
          {cartStatus === 'ready' && <span className="cart-count" aria-hidden="true">{count}</span>}
        </NavLink>}
        <LanguageToggle />
        <AccountMenu />
      </div>
    </header>
  )
}

function AccountSummary({ account }: { account: AccountDetails }) {
  const { t } = useTranslation()
  return (
    <div className="account-summary">
      <strong>{account.name || t('accountDetails')}</strong>
      {account.email && <span>{account.email}</span>}
      {account.phone && <span><bdi>{account.phone}</bdi>{!account.phone_verified && <> · {t('phoneUnverified')}</>}</span>}
    </div>
  )
}

function AccountMenu() {
  const { t } = useTranslation()
  const session = useStore(s => s.session)
  const [open, setOpen] = useState(false)
  const [signingOut, setSigningOut] = useState(false)
  const [signOutFailed, setSignOutFailed] = useState(false)
  const root = useRef<HTMLDivElement>(null)
  const trigger = useRef<HTMLButtonElement>(null)
  const panelId = useId()

  useEffect(() => {
    if (!open) return
    const closeOutside = (event: PointerEvent) => {
      if (event.target instanceof Node && !root.current?.contains(event.target)) setOpen(false)
    }
    const escape = (event: KeyboardEvent) => {
      if (event.key !== 'Escape') return
      if (root.current?.contains(document.activeElement)) trigger.current?.focus()
      setOpen(false)
    }
    document.addEventListener('pointerdown', closeOutside)
    document.addEventListener('keydown', escape)
    return () => {
      document.removeEventListener('pointerdown', closeOutside)
      document.removeEventListener('keydown', escape)
    }
  }, [open])

  const signOut = async () => {
    setSigningOut(true)
    setSignOutFailed(false)
    try {
      await api('/auth/logout', { method: 'POST' })
      window.location.replace('/')
    } catch {
      setSignOutFailed(true)
    } finally {
      setSigningOut(false)
    }
  }

  return (
    <div
      className="account-menu"
      ref={root}
      onPointerEnter={event => { if (event.pointerType === 'mouse') setOpen(true) }}
      onPointerLeave={event => {
        if (event.pointerType === 'mouse' && !root.current?.contains(document.activeElement)) setOpen(false)
      }}
      onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false) }}
    >
      <button
        ref={trigger}
        className="icon-button account-trigger"
        type="button"
        aria-label={t('account')}
        aria-expanded={open}
        aria-controls={panelId}
        onClick={event => {
          if (event.detail > 0 && event.nativeEvent instanceof PointerEvent && event.nativeEvent.pointerType === 'mouse') setOpen(true)
          else setOpen(value => !value)
        }}
      ><User size={21} aria-hidden="true" /></button>
      <div id={panelId} className="account-dropdown" hidden={!open}>
        <div className="account-panel">
          {session.status === 'loading' && <span role="status">{t('loading')}</span>}
          {session.status === 'anonymous' && <Link to="/login" onClick={() => setOpen(false)}>{t('login')}</Link>}
          {session.status === 'unavailable' && (
            <>
              <p>{t('accountLoadFailed')}</p>
              <button type="button" onClick={() => void loadSession()}>{t('retry')}</button>
            </>
          )}
          {session.status === 'authenticated' && (
            <>
              <AccountSummary account={session.account} />
              <Link to="/account" onClick={() => setOpen(false)}>{t('accountDetails')}</Link>
              {session.account.role === 'customer'
                ? <Link to="/account/orders" onClick={() => setOpen(false)}>{t('orderHistory')}</Link>
                : <Link to={staffPortals[session.account.role].path} onClick={() => setOpen(false)}>{t(staffPortals[session.account.role].label)}</Link>}
              {signOutFailed && <p className="error-message" role="alert">{t('signOutFailed')}</p>}
              <button type="button" disabled={signingOut} onClick={signOut}>{t('signOut')}</button>
            </>
          )}
        </div>
      </div>
    </div>
  )
}

function BottomNav() {
  const { t } = useTranslation()
  const session = useStore(s => s.session)
  const portal = session.status === 'authenticated' && session.account.role !== 'customer' ? staffPortals[session.account.role] : null
  return <nav className="bottom-nav" aria-label={t('navigation')}>
    <NavLink to="/" end><Home size={21} aria-hidden="true" /><span>{t('home')}</span></NavLink>
    <NavLink to="/categories"><Grid3X3 size={21} aria-hidden="true" /><span>{t('categories')}</span></NavLink>
    {canUseCart(session) && <>
      <NavLink to="/cart"><ShoppingCart size={21} aria-hidden="true" /><span>{t('cart')}</span></NavLink>
      <NavLink to="/account/orders"><Package size={21} aria-hidden="true" /><span>{t('orderHistory')}</span></NavLink>
    </>}
    {portal && <NavLink to={portal.path}><Package size={21} aria-hidden="true" /><span>{t(portal.label)}</span></NavLink>}
    <NavLink to="/account" end><User size={21} aria-hidden="true" /><span>{t('account')}</span></NavLink>
  </nav>
}

type Category = { id: number; slug: string; name_hi: string; name_en: string; is_featured: boolean; image_url?: string | null }
type CatalogueItem = { id: number; slug: string; name_hi: string; name_en: string; pack_size: string; unit: string; price_paise: number; stock: number; image_url?: string | null; description_hi?: string; description_en?: string }

function useStorefrontRequest<T>(path: string, delay = 0) {
  const [version, setVersion] = useState(0)
  const [result, setResult] = useState<{ path: string; version: number; data?: T; error?: string }>()
  useEffect(() => {
    const controller = new AbortController()
    const timer = window.setTimeout(() => {
      api(path, { signal: controller.signal }).then(data => {
        if (!controller.signal.aborted) setResult({ path, version, data })
      }).catch((err: Error) => {
        if (!controller.signal.aborted) setResult({ path, version, error: err.message })
      })
    }, delay)
    return () => {
      window.clearTimeout(timer)
      controller.abort()
    }
  }, [path, version, delay])
  const ready = result?.path === path && result.version === version
  return { loading: !ready, data: ready ? result.data : undefined, error: ready ? result.error : undefined, retry: () => setVersion(value => value + 1) }
}

function StorefrontStatus({ loading, error, retry }: { loading: boolean; error?: string; retry: () => void }) {
  const { t } = useTranslation()
  if (error) return <div className="error-message"><p role="alert">{error}</p><button className="icon-button" type="button" onClick={retry}>{t('retry')}</button></div>
  return loading ? <p role="status">{t('loading')}</p> : null
}

function ProductGrid({ products }: { products: CatalogueItem[] }) {
  const { t, i18n } = useTranslation()
  const cartAvailable = useStore(s => canUseCart(s.session))
  const cart = useStore(s => s.cart)
  const [pendingId, setPendingId] = useState<number | null>(null)
  const [added, setAdded] = useState('')
  const [error, setError] = useState('')
  const add = async (item: CatalogueItem, name: string) => {
    setPendingId(item.id)
    setError('')
    setAdded('')
    try {
      await addCartProduct(item.id)
      setAdded(name)
    } catch (err) { setError((err as Error).message) } finally { setPendingId(null) }
  }
  const updateQty = async (cartItem: CartItem, quantity: number) => {
    setPendingId(cartItem.product_id)
    setError('')
    setAdded('')
    try {
      await setCartItemQuantity(cartItem, quantity)
    } catch (err) { setError((err as Error).message) } finally { setPendingId(null) }
  }
  return <>
    {error && <p className="error-message" role="alert">{error}</p>}
    {added && <p className="notice" role="status">{i18n.language === 'hi' ? added + ' कार्ट में जोड़ दिया गया।' : added + ' added to cart.'}</p>}
    <div className="product-grid">{products.map(item => {
      const name = i18n.language === 'hi' ? item.name_hi : item.name_en
      const cartItem = cart.find(entry => entry.product_id === item.id)
      const isPending = pendingId === item.id
      return <article className="product-card" key={item.id}>
        <Link to={'/products/' + item.slug} className="product-image" aria-label={name}><ProductArtwork src={item.image_url} lazy /></Link>
        <div className={cartAvailable ? 'product-copy' : 'product-copy product-copy-readonly'}><h3><Link to={'/products/' + item.slug}>{name}</Link></h3><p>{item.pack_size} {item.unit}</p><strong>₹{(item.price_paise / 100).toFixed(2)}</strong><small>{item.stock ? item.stock + ' ' + t('stock') : t('outOfStock')}</small></div>
        {cartAvailable && (cartItem ? (
          <div className="card-quantity" role="group" aria-label={t('cartCount', { count: cartItem.quantity })}>
            <button type="button" aria-label={t('decrease', { name })} disabled={isPending} onClick={() => void updateQty(cartItem, cartItem.quantity - 1)}><Minus size={16} aria-hidden="true" /></button>
            <span aria-live="polite">{cartItem.quantity}</span>
            <button type="button" aria-label={t('increase', { name })} disabled={isPending || cartItem.quantity >= Math.min(item.stock, cartItem.available)} onClick={() => void updateQty(cartItem, cartItem.quantity + 1)}><Plus size={16} aria-hidden="true" /></button>
          </div>
        ) : (
          <button type="button" className="add-button" onClick={() => void add(item, name)} disabled={item.stock < 1 || isPending}><Plus size={17} aria-hidden="true" />{t('add')}</button>
        ))}
      </article>
    })}</div>
  </>
}

const cataloguePageSize = 24

function CatalogueResults({ search, category }: { search?: string; category?: string }) {
  const { t } = useTranslation()
  const [page, setPage] = useState(0)
  const query = new URLSearchParams({ limit: String(cataloguePageSize + 1), offset: String(page * cataloguePageSize) })
  if (search) query.set('search', search)
  if (category) query.set('category', category)
  const products = useStorefrontRequest<CatalogueItem[]>('/products?' + query, category ? 0 : 250)
  const hasNext = (products.data?.length ?? 0) > cataloguePageSize
  return <>
    <StorefrontStatus {...products} />
    {products.data && !products.data.length && <p className="empty-state">{t(category ? 'noProducts' : 'noResults')}</p>}
    {products.data && products.data.length > 0 && <ProductGrid products={products.data.slice(0, cataloguePageSize)} />}
    {(page > 0 || hasNext) && <div className="owner-actions">
      <button className="icon-button" type="button" disabled={!page || products.loading} onClick={() => setPage(current => current - 1)}>{t('previous')}</button>
      <span aria-live="polite">{t('page', { number: page + 1 })}</span>
      <button className="icon-button" type="button" disabled={!hasNext || products.loading} onClick={() => setPage(current => current + 1)}>{t('more')}</button>
    </div>}
  </>
}

function formatTime12Hour(value: string) {
  const match = /^([01]\d|2[0-3]):([0-5]\d)$/.exec(value.trim())
  if (!match) return value
  const hours = Number(match[1])
  const minutes = match[2]
  const period = hours >= 12 ? 'PM' : 'AM'
  const hour12 = hours % 12 || 12
  return `${hour12}:${minutes} ${period}`
}

type StorefrontDetails = { shop_phone?: string; shop_village?: string; opening_time?: string; closing_time?: string; order_cutoff_time?: string; online_orders_enabled: boolean }

function HomePage() {
  const { t, i18n } = useTranslation()
  const categories = useStorefrontRequest<Category[]>('/categories')
  const store = useStorefrontRequest<StorefrontDetails>('/store')
  const [search, setSearch] = useState('')
  const featured = categories.data?.filter(category => category.is_featured).slice(0, 8)
  return <main>
    <div className="search-wrap"><Search size={20} aria-hidden="true" /><input aria-label={t('search')} maxLength={255} value={search} onChange={event => setSearch(event.target.value)} placeholder={t('search')} /></div>
    <section className="hero-card">
      <div><span className="eyebrow">{t('brand')} · {t('delivery')}</span><h1>{t('tagline')}</h1><p>{i18n.language === 'hi' ? 'ग्रामीण परिवारों के लिए रोज़मर्रा का सामान, अब आसान ऑर्डर।' : 'Daily essentials for village homes, now easy to order.'}</p></div>
      <div className="hero-illustration" aria-hidden="true">🛍️</div>
    </section>
    {store.data && <div className="store-details">
      {store.data.shop_village && <span>{store.data.shop_village}</span>}
      {store.data.opening_time && store.data.closing_time && <span>{t('storeHours')} {formatTime12Hour(store.data.opening_time)}–{formatTime12Hour(store.data.closing_time)}</span>}
      {store.data.order_cutoff_time && <span>{t('orderCutoff')} {formatTime12Hour(store.data.order_cutoff_time)}</span>}
      {store.data.shop_phone && <a href={'tel:' + store.data.shop_phone} className="icon-button">{t('contactShop')}</a>}
      {!store.data.online_orders_enabled && <span>{t('ordersPaused')}</span>}
    </div>}
    <section>
      <div className="section-heading"><h2>{t('categories')}</h2><Link to="/categories">{t('viewAll')} →</Link></div>
      <StorefrontStatus {...categories} />
      <div className="category-grid">{featured?.map(category => <Link className="category-card" to={'/categories/' + category.slug} key={category.id}><div className="category-art"><CategoryArtwork category={category} /></div><span>{i18n.language === 'hi' ? category.name_hi : category.name_en}</span></Link>)}</div>
    </section>
    <section>
      <div className="section-heading"><h2>{t(search.trim() ? 'products' : 'popular')}</h2></div>
      <CatalogueResults key={search.trim()} search={search.trim()} />
    </section>
  </main>
}

function CategoriesPage() {
  const { i18n, t } = useTranslation()
  const categories = useStorefrontRequest<Category[]>('/categories')
  const [search, setSearch] = useState('')
  const visible = categories.data?.filter(category =>
    (category.name_en + ' ' + category.name_hi).toLowerCase().includes(search.trim().toLowerCase()),
  )
  return <main>
    <div className="page-title"><h1>{t('categories')}</h1></div>
    <div className="search-wrap"><Search size={20} aria-hidden="true" /><input aria-label={t('searchCategories')} value={search} onChange={event => setSearch(event.target.value)} placeholder={t('searchCategories')} /></div>
    <StorefrontStatus {...categories} />
    {visible && !visible.length && <p className="empty-state">{t('noCategories')}</p>}
    <div className="category-directory">{visible?.map(category => <Link to={'/categories/' + category.slug} className="directory-card" key={category.id}><div className="directory-art"><CategoryArtwork category={category} /></div><strong>{i18n.language === 'hi' ? category.name_hi : category.name_en}</strong></Link>)}</div>
  </main>
}

function CategoryPage() {
  const { i18n, t } = useTranslation()
  const { slug } = useParams()
  const categories = useStorefrontRequest<Category[]>('/categories')
  const category = categories.data?.find(entry => entry.slug === slug)
  return <main>
    <Link className="back-link" to="/categories"><ArrowLeft size={18} aria-hidden="true" />{t('categories')}</Link>
    <div className="page-title"><h1>{category ? i18n.language === 'hi' ? category.name_hi : category.name_en : t('products')}</h1></div>
    <CatalogueResults key={slug} category={slug} />
  </main>
}

function ProductPage() {
  const { i18n, t } = useTranslation()
  const cartAvailable = useStore(s => canUseCart(s.session))
  const cart = useStore(s => s.cart)
  const { slug } = useParams()
  const details = useStorefrontRequest<CatalogueItem>('/products/' + encodeURIComponent(slug || ''))
  const [action, setAction] = useState<{ slug: string | undefined; pending?: boolean; error?: string; added?: boolean }>()
  const product = details.data
  const cartItem = product ? cart.find(entry => entry.product_id === product.id) : undefined
  const current = action?.slug === slug ? action : undefined
  const add = async () => {
    if (!product) return
    setAction({ slug, pending: true })
    try {
      await addCartProduct(product.id)
      setAction({ slug, added: true })
    } catch (err) { setAction({ slug, error: (err as Error).message }) }
  }
  const updateQty = async (quantity: number) => {
    if (!cartItem) return
    setAction({ slug, pending: true })
    try {
      await setCartItemQuantity(cartItem, quantity)
      setAction({ slug })
    } catch (err) { setAction({ slug, error: (err as Error).message }) }
  }
  const name = i18n.language === 'hi' ? product?.name_hi : product?.name_en
  return <main>
    <StorefrontStatus {...details} />
    {product && <div className="product-detail">
      <div className="product-detail-image"><ProductArtwork src={product.image_url} alt={name} /></div>
      <div>
        <h1>{name}</h1><p>{product.pack_size} {product.unit}</p><strong>₹{(product.price_paise / 100).toFixed(2)}</strong>
        <p>{i18n.language === 'hi' ? product.description_hi : product.description_en}</p>
        <p>{product.stock ? product.stock + ' ' + t('stock') : t('outOfStock')}</p>
        {cartAvailable && (cartItem ? (
          <div className="card-quantity card-quantity-inline" role="group" aria-label={t('cartCount', { count: cartItem.quantity })}>
            <button type="button" aria-label={t('decrease', { name })} disabled={current?.pending} onClick={() => void updateQty(cartItem.quantity - 1)}><Minus size={16} aria-hidden="true" /></button>
            <span aria-live="polite">{cartItem.quantity}</span>
            <button type="button" aria-label={t('increase', { name })} disabled={current?.pending || cartItem.quantity >= Math.min(product.stock, cartItem.available)} onClick={() => void updateQty(cartItem.quantity + 1)}><Plus size={16} aria-hidden="true" /></button>
          </div>
        ) : (
          <button className="primary-button" type="button" disabled={product.stock < 1 || current?.pending} onClick={() => void add()}>{t(current?.pending ? 'loading' : 'add')}</button>
        ))}
        {current?.error && <p className="error-message" role="alert">{current.error}</p>}
        {current?.added && <p className="notice" role="status">{i18n.language === 'hi' ? 'सामान कार्ट में जोड़ दिया गया।' : 'Product added to cart.'}</p>}
      </div>
    </div>}
  </main>
}

function CartPage() {
  const { t, i18n } = useTranslation()
  const items = useStore(s => s.cart)
  const subtotal = useStore(s => s.subtotal)
  const cartStatus = useStore(s => s.cartStatus)
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const changeQuantity = async (item: CartItem, quantity: number) => {
    setPending(true)
    setError('')
    try {
      if (quantity < 1) await api(`/cart/items/${item.id}`, { method: 'DELETE' })
      else await api(`/cart/items/${item.id}`, { method: 'PATCH', body: JSON.stringify({ quantity }) })
      await refreshCart()
    } catch (err: any) { setError(err.message) } finally { setPending(false) }
  }
  return (
    <main>
      <div className="page-title"><h1>{t('cart')}</h1></div>
      {error && <div className="error-message" role="alert">{error}</div>}
      {cartStatus === 'loading' && <p role="status">{t('loading')}</p>}
      {cartStatus === 'error' && <div className="error-message"><p role="alert">{t('cartLoadFailed')}</p><button className="primary-button" type="button" onClick={() => { useStore.setState({ cartStatus: 'loading' }); void refreshCart() }}>{t('retry')}</button></div>}
      {cartStatus === 'ready' && (items.length === 0 ? (
        <div className="empty-state"><ShoppingCart size={48} aria-hidden="true" /><h2>{t('empty')}</h2><Link className="primary-button" to="/">{t('addProduct')}</Link></div>
      ) : (
        <>
          <div className="cart-list">
            {items.map(item => {
              const name = (i18n.language === 'hi' ? item.name_hi : item.name_en) || item.name
              return (
                <div className="cart-row" key={item.id}>
                  <div className="cart-thumb"><ProductArtwork src={item.image_url} /></div>
                  <div><strong>{name}</strong><p>₹{(item.price_paise / 100).toFixed(2)}</p></div>
                  <div className="quantity">
                    <button type="button" aria-label={t('decrease', { name })} disabled={pending} onClick={() => changeQuantity(item, item.quantity - 1)}><Minus size={16} aria-hidden="true" /></button>
                    <span aria-live="polite">{item.quantity}</span>
                    <button type="button" aria-label={t('increase', { name })} disabled={pending || item.quantity >= item.available} onClick={() => changeQuantity(item, item.quantity + 1)}><Plus size={16} aria-hidden="true" /></button>
                  </div>
                </div>
              )
            })}
          </div>
          <div className="cart-summary"><div><span>{t('subtotal')}</span><strong>₹{(subtotal / 100).toFixed(2)}</strong></div><Link className="primary-button" to="/checkout">{t('checkout')}</Link></div>
        </>
      ))}
    </main>
  )
}

function ProtectedRoute({ children, role, allowGuest = false }: { children: React.ReactNode; role?: AccountRole; allowGuest?: boolean }) {
  const { t } = useTranslation()
  const session = useStore(s => s.session)
  const { pathname } = useLocation()
  if (session.status === 'loading') return <main><p role="status">{t('loading')}</p></main>
  if (session.status === 'unavailable') return <main><p role="alert">{t('accountLoadFailed')}</p><button className="primary-button" onClick={() => void loadSession()}>{t('retry')}</button></main>
  if (allowGuest && session.status === 'anonymous') return children
  if (session.status !== 'authenticated') return <Navigate to="/login" state={{ returnTo: pathname }} replace />
  if (role && role !== session.account.role) return <Navigate to={accountDestination(session.account.role)} replace />
  return children
}

function LoginPage() {
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const { state } = useLocation()
  const [params] = useSearchParams()
  const [providers, setProviders] = useState<{ google: boolean; development: boolean; email: boolean } | null>(null)
  const [email, setEmail] = useState('')
  const [code, setCode] = useState('')
  const [codeRequested, setCodeRequested] = useState(false)
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const intended = state?.returnTo
  const returnTo = intended === '/checkout' || intended === '/account/orders' ? intended : '/account'
  const googleResult = params.get('google')
  useEffect(() => {
    api('/auth/providers').then(setProviders).catch(() => setProviders({ google: false, development: false, email: false }))
  }, [])

  const startGoogle = async () => {
    if (pending) return
    setPending(true)
    setError('')
    try {
      const guestKey = useStore.getState().guestKey
      const result = await api('/auth/google/start', {
        method: 'POST',
        body: JSON.stringify({ return_to: returnTo, ...(guestKey && { guest_key: guestKey }) }),
      })
      window.location.assign(result.authorization_url)
    } catch {
      setError(t('googleFailed'))
      setPending(false)
    }
  }

  const devLogin = async () => {
    if (pending) return
    setPending(true)
    setError('')
    try {
      const guestKey = useStore.getState().guestKey
      const payload: { email: string; guest_key?: string } = { email }
      if (guestKey) payload.guest_key = guestKey
      const data = await api('/auth/dev-login', { method: 'POST', body: JSON.stringify(payload) })
      await loadSession()
      navigate(accountDestination(data.user.role, returnTo), { replace: true })
    } catch (error: any) { setError(error.message) } finally { setPending(false) }
  }
  const sendEmail = async () => {
    setPending(true)
    setError('')
    try {
      await api('/auth/email/start', { method: 'POST', body: JSON.stringify({ email, locale: i18n.language }) })
      setCodeRequested(true)
    } catch (err) { setError((err as Error).message) } finally { setPending(false) }
  }
  const verify = async () => {
    setPending(true)
    setError('')
    try {
      const guestKey = useStore.getState().guestKey
      const result = await api('/auth/email/verify', { method: 'POST', body: JSON.stringify({ email, code, ...(guestKey && { guest_key: guestKey }) }) })
      await loadSession()
      navigate(accountDestination(result.role, returnTo), { replace: true })
    } catch (err) { setError(err instanceof ApiError && err.status === 400 ? t('invalidCode') : (err as Error).message) } finally { setPending(false) }
  }
  const message = error || (googleResult === 'account' ? t('googleAccount') : googleResult === 'failed' ? t('googleFailed') : '')
  return (
    <main className="auth-layout">
      <form className="auth-card" onSubmit={event => {
        event.preventDefault()
        if (pending) return
        if (providers?.email) void (codeRequested ? verify() : sendEmail())
        else if (providers?.development) void devLogin()
      }}>
        <h1>{t('login')}</h1>
        {message && <p className="error-message" role="alert">{message}</p>}
        {!providers && <p role="status">{t('loading')}</p>}
        {providers?.google && (
          <button className="primary-button" type="button" onClick={startGoogle} disabled={pending}>
            {pending ? t('processing') : t('googleLogin')}
          </button>
        )}
        {(providers?.development || providers?.email) && (
          <>
            <label>{t('email')}<input type="email" autoComplete="email" required disabled={pending} value={email} onChange={event => { setEmail(event.target.value); setCode(''); setCodeRequested(false); setError('') }} /></label>
            {providers.email && <>
              {codeRequested && <>
                <p role="status">{t('emailHelp')}</p>
                <label>{t('emailCode')}<input required inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} value={code} disabled={pending} onChange={event => setCode(event.target.value)} /></label>
              </>}
              <button className="primary-button" type="submit" disabled={pending}>{t(codeRequested ? 'verifyCode' : 'sendCode')}</button>
              {codeRequested && <button className="icon-button" type="button" disabled={pending} onClick={() => void sendEmail()}>{t('sendCode')}</button>}
            </>}
            {providers.development && (providers.email
              ? <button className="icon-button" type="button" disabled={pending || !email} onClick={() => void devLogin()}>{t('demoLogin')}</button>
              : <button className="primary-button" type="submit" disabled={pending}>{t('demoLogin')}</button>)}
          </>
        )}
        {providers && !providers.google && !providers.development && !providers.email && <p>{t('loginUnavailable')}</p>}
      </form>
    </main>
  )
}

function newAddress(account?: AccountDetails): AddressDraft {
  return { recipient_name: account?.name || '', recipient_phone: account?.phone || '', village: '', landmark: null, pin_code: null, instructions: null, latitude: null, longitude: null }
}

function addressInput(draft: AddressDraft): AddressDraft {
  return {
    recipient_name: draft.recipient_name.trim(), recipient_phone: draft.recipient_phone.trim(), village: draft.village.trim(),
    landmark: draft.landmark?.trim() || null, pin_code: draft.pin_code?.trim() || null, instructions: draft.instructions?.trim() || null,
    latitude: draft.latitude, longitude: draft.longitude,
  }
}

function AddressFields({ value, onChange, disabled }: { value: AddressDraft; onChange: (draft: AddressDraft) => void; disabled: boolean }) {
  const { t } = useTranslation()
  const [locating, setLocating] = useState(false)
  const [locationError, setLocationError] = useState(false)
  const [mapOpen, setMapOpen] = useState(false)
  const latest = useRef(value)
  useEffect(() => { latest.current = value }, [value])

  const captureLocation = () => {
    setLocationError(false)
    if (!navigator.geolocation) {
      setLocationError(true)
      return
    }
    setLocating(true)
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        setLocating(false)
        onChange({ ...latest.current, latitude: coords.latitude, longitude: coords.longitude })
      },
      () => { setLocating(false); setLocationError(true) },
      { timeout: 10000 },
    )
  }

  return (
    <fieldset className="address-fields" disabled={disabled}>
      <label>{t('name')}<input required autoComplete="shipping name" minLength={2} maxLength={255} value={value.recipient_name} onChange={event => onChange({ ...value, recipient_name: event.target.value })} /></label>
      <label>{t('phone')}<input required type="tel" autoComplete="shipping tel" minLength={10} maxLength={20} value={value.recipient_phone} onChange={event => onChange({ ...value, recipient_phone: event.target.value })} /></label>
      <label>{t('village')}<input required maxLength={255} value={value.village} onChange={event => onChange({ ...value, village: event.target.value })} /></label>
      <label>{t('landmark')}<input maxLength={255} value={value.landmark || ''} onChange={event => onChange({ ...value, landmark: event.target.value || null })} /></label>
      <label>{t('pinCode')}<input autoComplete="shipping postal-code" inputMode="numeric" pattern="[1-9][0-9]{5}" maxLength={6} value={value.pin_code || ''} onChange={event => onChange({ ...value, pin_code: event.target.value || null })} /></label>
      <label>{t('instructions')}<textarea rows={2} maxLength={1000} value={value.instructions || ''} onChange={event => onChange({ ...value, instructions: event.target.value || null })} /></label>
      {value.latitude !== null && value.longitude !== null ? (
        <><span role="status">{t('locationAdded')}</span><button className="icon-button" type="button" onClick={() => onChange({ ...value, latitude: null, longitude: null })}>{t('removeLocation')}</button></>
      ) : (
        <button className="icon-button" type="button" disabled={locating} onClick={captureLocation}>{t(locating ? 'loading' : 'useLocation')}</button>
      )}
      {locationError && <span role="status">{t('locationFailed')}</span>}
      {tileUrl && <button className="icon-button" type="button" aria-expanded={mapOpen} onClick={() => setMapOpen(isOpen => !isOpen)}>{t(mapOpen ? 'hideMap' : 'choosePin')}</button>}
      {tileUrl && mapOpen && <div className="address-map-frame">
        <p>{t('mapHelp')}</p>
        <Suspense fallback={<p role="status">{t('loading')}</p>}>
          <AddressMap tileUrl={tileUrl} attribution={import.meta.env.VITE_APNA_MAP_ATTRIBUTION}
            point={value.latitude !== null && value.longitude !== null ? [value.latitude, value.longitude] : null}
            onSelect={([latitude, longitude]) => { if (!disabled) onChange({ ...value, latitude, longitude }) }} />
        </Suspense>
      </div>}
    </fieldset>
  )
}

function QuoteSummary({ quote }: { quote: Quote | OrderResult }) {
  const { t } = useTranslation()
  return (
    <dl className="quote-summary">
      <div><dt>{t('subtotal')}</dt><dd>₹{(quote.subtotal_paise / 100).toFixed(2)}</dd></div>
      <div><dt>{t('deliveryFee')}</dt><dd>₹{(quote.delivery_fee_paise / 100).toFixed(2)}</dd></div>
      <div><dt>{t('total')}</dt><dd><strong>₹{(quote.total_paise / 100).toFixed(2)}</strong></dd></div>
      {quote.delivery_date && <div><dt>{t('deliveryDate')}</dt><dd>{quote.delivery_date}{quote.delivery_start_time && quote.delivery_end_time && <> · {formatTime12Hour(quote.delivery_start_time)}–{formatTime12Hour(quote.delivery_end_time)}</>}</dd></div>}
    </dl>
  )
}

function CheckoutPage() {
  const { t, i18n } = useTranslation()
  const session = useStore(s => s.session)
  const items = useStore(s => s.cart)
  const cartStatus = useStore(s => s.cartStatus)
  const account = session.status === 'authenticated' ? session.account : undefined
  const storageKey = account?.id ? 'apna.checkout.pending.' + account.id : null
  const [recovered] = useState<OrderRequest | null>(() => {
    const saved = storageKey && sessionStorage.getItem(storageKey)
    if (!saved) return null
    try {
      const draft = JSON.parse(saved) as OrderRequest | null
      return draft?.expected_quote ? draft : null
    } catch { return null }
  })
  const [addresses, setAddresses] = useState<AddressOption[]>([])
  const [addressesLoading, setAddressesLoading] = useState(true)
  const [addressId, setAddressId] = useState<number | null>(null)
  const [draft, setDraft] = useState(() => newAddress(account))
  const [addressChanged, setAddressChanged] = useState(false)
  const [review, setReview] = useState<{ request: OrderRequest; items: QuotedItem[] } | null>(recovered ? { request: recovered, items: [] } : null)
  const [receipt, setReceipt] = useState<OrderResult | null>(null)
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const [outcomeUnknown, setOutcomeUnknown] = useState(Boolean(recovered))
  const [addressVersion, setAddressVersion] = useState(0)
  const [addressUnavailable, setAddressUnavailable] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    api('/users/me/addresses', { signal: controller.signal })
      .then((list: AddressOption[]) => {
        setAddresses(list)
        const preferred = list.find(address => address.is_default) || list[0]
        if (preferred) {
          setAddressId(preferred.id)
          setDraft(preferred)
        }
      })
      .catch(() => { if (!controller.signal.aborted) setAddressUnavailable(true) })
      .finally(() => { if (!controller.signal.aborted) setAddressesLoading(false) })
    return () => controller.abort()
  }, [addressVersion])

  const prepareReview = async (event: React.FormEvent) => {
    event.preventDefault()
    if (pending || !items.length) return
    setPending(true)
    setError('')
    try {
      if (!account?.phone) {
        setAccount(await api('/users/me', { method: 'PATCH', body: JSON.stringify({ phone: draft.recipient_phone }) }))
      }
      let selected = addressId
      if (!selected || addressChanged) {
        const addressFields = addressInput(draft)
        const saved = await api(selected ? '/users/me/addresses/' + selected : '/users/me/addresses', {
          method: selected ? 'PATCH' : 'POST',
          body: JSON.stringify(selected ? addressFields : { ...addressFields, is_default: !addresses.length }),
        })
        const savedAddress = { ...addressFields, ...saved, label: addresses.find(address => address.id === saved.id)?.label || 'Home' }
        setAddresses(current => [...current.filter(address => address.id !== saved.id), savedAddress])
        selected = saved.id
        setAddressId(selected)
        setAddressChanged(false)
      }
      if (!selected) throw new Error(t('newAddress'))
      const { items: quotedItems, subtotal_paise, delivery_fee_paise, total_paise, delivery_date, delivery_start_time, delivery_end_time, unit_prices } = await api('/checkout/validate?address_id=' + selected, { method: 'POST' }) as Quote & { items: QuotedItem[] }
      setReview({
        items: quotedItems,
        request: {
          address_id: selected,
          idempotency_key: createIdempotencyKey(),
          items: quotedItems.map(item => ({ product_id: item.product_id, quantity: item.quantity })),
          expected_quote: { subtotal_paise, delivery_fee_paise, total_paise, delivery_date, delivery_start_time, delivery_end_time, unit_prices },
        },
      })
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('reviewAgain'))
    } finally {
      setPending(false)
    }
  }

  const place = async () => {
    if (pending || !review) return
    setPending(true)
    setError('')
    try {
      if (storageKey) sessionStorage.setItem(storageKey, JSON.stringify(review.request))
      const order: OrderResult = await api('/checkout/place-order', { method: 'POST', body: JSON.stringify(review.request) })
      if (storageKey) sessionStorage.removeItem(storageKey)
      setReceipt(order)
      setOutcomeUnknown(false)
      useStore.getState().setCart([], 0)
      void refreshCart()
    } catch (err) {
      if (err instanceof ApiError && [409, 422].includes(err.status)) {
        if (storageKey) sessionStorage.removeItem(storageKey)
        setReview(null)
        setOutcomeUnknown(false)
        setError(err.message)
        await refreshCart()
      } else {
        setOutcomeUnknown(true)
        setError(t('retryPlacement'))
      }
    } finally {
      setPending(false)
    }
  }

  return (
    <main>
      <div className="page-title"><h1>{t('checkout')}</h1></div>
      {error && <p className="error-message" role="alert">{error}</p>}
      {outcomeUnknown && !error && <p role="status">{t('retryPlacement')}</p>}
      {receipt ? (
        <section className="form-card" aria-label={t('receipt')}>
          <p className="notice" role="status">{t('orderConfirmed', { orderNumber: receipt.order_number })}</p>
          <QuoteSummary quote={receipt} />
          <Link className="primary-button" to={'/account/orders/' + receipt.id}>{t('receipt')}</Link>
        </section>
      ) : review ? (
        <div className="checkout-layout">
          <section className="form-card" aria-labelledby="checkout-review">
            <h2 id="checkout-review">{t('reviewOrder')}</h2>
            {review.items.length > 0 && <p>{draft.recipient_name} · {draft.village}{draft.landmark && <> · {draft.landmark}</>}</p>}
            <ul className="review-items">{review.items.map(item => (
              <li key={item.product_id}><span>{i18n.language === 'hi' ? item.name_hi : item.name_en} × {item.quantity}</span><span>₹{(item.price_paise * item.quantity / 100).toFixed(2)}</span></li>
            ))}</ul>
            <button className="primary-button" type="button" disabled={pending} onClick={() => void place()}>{t(pending ? 'processing' : outcomeUnknown ? 'retry' : 'order')}</button>
            <button className="icon-button" type="button" disabled={pending || outcomeUnknown} onClick={() => { setReview(null); setError('') }}>{t('editAddress')}</button>
          </section>
          <aside className="payment-note"><QuoteSummary quote={review.request.expected_quote} /><p>{t('manualPay')}</p></aside>
        </div>
      ) : (
        <div className="checkout-layout">
          <form className="form-card" onSubmit={prepareReview}>
            {addressesLoading && <p role="status">{t('loading')}</p>}
            {addressUnavailable && <p className="error-message" role="alert">{t('accountLoadFailed')} <button className="icon-button" type="button" onClick={() => { setAddressesLoading(true); setAddressUnavailable(false); setAddressVersion(version => version + 1) }}>{t('retry')}</button></p>}
            {!addressesLoading && !addressUnavailable && (
              <>
                {addresses.length > 0 && <label>{t('savedAddress')}
                  <select disabled={pending} value={addressId ?? ''} onChange={event => {
                    const address = addresses.find(option => option.id === Number(event.target.value))
                    setAddressId(address?.id ?? null)
                    setDraft(address || newAddress(account))
                    setAddressChanged(false)
                  }}>
                    <option value="">{t('newAddress')}</option>
                    {addresses.map(address => <option value={address.id} key={address.id}>{address.label} · {address.village}</option>)}
                  </select>
                </label>}
                <AddressFields key={addressId ?? 'new'} value={draft} disabled={pending} onChange={value => { setDraft(value); setAddressChanged(true) }} />
                <button className="primary-button" type="submit" disabled={pending || cartStatus !== 'ready' || !items.length}>{t(pending ? 'processing' : 'reviewOrder')}</button>
              </>
            )}
            {cartStatus === 'error' && <p className="error-message" role="alert">{t('cartLoadFailed')} <button className="icon-button" type="button" onClick={() => void refreshCart()}>{t('retry')}</button></p>}
            {cartStatus === 'ready' && !items.length && <Link to="/cart">{t('empty')}</Link>}
          </form>
          <aside className="payment-note"><strong>{t('delivery')}</strong><p>{t('manualPay')}</p></aside>
        </div>
      )}
    </main>
  )
}

function AccountPage() {
  const { t } = useTranslation()
  const session = useStore(s => s.session)
  if (session.status !== 'authenticated') return null
  const { account } = session
  return (
    <main>
      <div className="page-title"><h1>{t('accountDetails')}</h1></div>
      <div className="account-page-card">
        <AccountSummary account={account} />
        {account.role === 'customer'
          ? <Link className="primary-button" to="/account/orders">{t('orderHistory')}</Link>
          : <Link className="primary-button" to={staffPortals[account.role].path}>{t(staffPortals[account.role].label)}</Link>}
      </div>
      <ProfileEditor account={account} />
      {account.role === 'customer' && <AddressBook account={account} />}
    </main>
  )
}

function ProfileEditor({ account }: { account: AccountDetails }) {
  const { t } = useTranslation()
  const [pending, setPending] = useState(false)
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState('')
  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setPending(true)
    setSaved(false)
    setError('')
    const form = new FormData(event.currentTarget)
    const fullName = String(form.get('name') || '').trim()
    const phone = String(form.get('phone') || '').trim()
    try {
      const profile = await api('/users/me', { method: 'PATCH', body: JSON.stringify({ full_name: fullName, phone: phone || null, locale: i18n.language }) })
      setAccount(profile)
      setSaved(true)
    } catch (err) { setError((err as Error).message) } finally { setPending(false) }
  }
  return <form className="form-card account-editor" onSubmit={submit}>
    <h2>{t('editProfile')}</h2>
    <label>{t('name')}<input name="name" type="text" autoComplete="name" defaultValue={account.name || ''} minLength={2} maxLength={255} required /></label>
    <label>{t('phone')}<input name="phone" type="tel" autoComplete="tel" defaultValue={account.phone || ''} required={Boolean(account.phone)} minLength={10} maxLength={20} /></label>
    {error && <p role="alert" className="error-message">{error}</p>}
    {saved && <p role="status">{t('saved')}</p>}
    <button className="primary-button" type="submit" disabled={pending}>{t(pending ? 'processing' : 'save')}</button>
  </form>
}

function AddressBook({ account }: { account: AccountDetails }) {
  const { t } = useTranslation()
  const [saved, setSaved] = useState<AddressOption[] | null>(null)
  const [editId, setEditId] = useState<number | null>(null)
  const [draft, setDraft] = useState<AddressDraft | null>(null)
  const [isDefault, setIsDefault] = useState(false)
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const [version, setVersion] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    api('/users/me/addresses', { signal: controller.signal }).then(setSaved).catch(err => {
      if (!controller.signal.aborted) setError(err.message)
    })
    return () => controller.abort()
  }, [version])
  const start = (address?: AddressOption) => {
    setEditId(address?.id ?? null)
    setDraft(address || newAddress(account))
    setIsDefault(address?.is_default ?? !saved?.length)
    setError('')
  }
  const persist = async (event: React.FormEvent) => {
    event.preventDefault()
    if (!draft) return
    setPending(true)
    setError('')
    try {
      await api('/users/me/addresses' + (editId ? '/' + editId : ''), {
        method: editId ? 'PATCH' : 'POST', body: JSON.stringify({ ...addressInput(draft), is_default: isDefault }),
      })
      setDraft(null)
      setVersion(value => value + 1)
    } catch (err) { setError((err as Error).message) } finally { setPending(false) }
  }
  const remove = async (address: AddressOption) => {
    if (!window.confirm(t('confirmRemoveAddress'))) return
    setPending(true)
    setError('')
    try {
      await api('/users/me/addresses/' + address.id, { method: 'DELETE' })
      if (editId === address.id) setDraft(null)
      setVersion(value => value + 1)
    } catch (err) { setError((err as Error).message) } finally { setPending(false) }
  }
  return <section aria-labelledby="address-book-heading">
    <h2 id="address-book-heading">{t('savedAddresses')}</h2>
    {error && <p role="alert" className="error-message">{error}</p>}
    {!saved && !error && <p role="status">{t('loading')}</p>}
    {!saved && error && <button className="icon-button" type="button" onClick={() => { setError(''); setVersion(value => value + 1) }}>{t('retry')}</button>}
    {saved && <>
      <div className="admin-list">{saved.map(address => <article className="admin-row" key={address.id}>
        <div><strong>{address.recipient_name}</strong><p>{[address.village, address.landmark, address.pin_code].filter(Boolean).join(' · ')}</p>{address.is_default && <small>{t('defaultAddress')}</small>}</div>
        <div className="owner-actions"><button className="icon-button" type="button" disabled={pending} onClick={() => start(address)}>{t('editAddress')}</button><button className="icon-button" type="button" disabled={pending} onClick={() => void remove(address)}>{t('removeAddress')}</button></div>
      </article>)}</div>
      <button className="primary-button" type="button" disabled={pending} onClick={() => start()}>{t('newAddress')}</button>
    </>}
    {draft && <form className="form-card account-editor" onSubmit={persist}>
      <AddressFields key={editId || 'new'} value={draft} onChange={setDraft} disabled={pending} />
      <label className="owner-check"><input type="checkbox" checked={isDefault} onChange={event => setIsDefault(event.target.checked)} />{t('defaultAddress')}</label>
      <button className="primary-button" type="submit" disabled={pending}>{t(pending ? 'processing' : 'save')}</button>
    </form>}
  </section>
}

function OrdersPage() {
  const { t, i18n } = useTranslation()
  const orders = useStorefrontRequest<(OrderResult & { payment_status: string })[]>('/orders')
  return <main><div className="page-title"><h1>{t('orderHistory')}</h1></div>
    <StorefrontStatus {...orders} />
    {orders.data?.length === 0 && <div className="empty-state"><Package size={40} aria-hidden="true" /><h2>{i18n.language === 'hi' ? 'अभी कोई ऑर्डर नहीं' : 'No orders yet'}</h2></div>}
    {orders.data && orders.data.length > 0 && <div className="admin-list">{orders.data.map(order => <div className="admin-row" key={order.id}>
      <div><Link to={'/account/orders/' + order.id}>{order.order_number}</Link><p>{t('statuses.' + order.status)} · ₹{(order.total_paise / 100).toFixed(2)}</p><small>{t('paymentStatuses.' + order.payment_status)}</small></div>
    </div>)}</div>}
  </main>
}

function ReceiptPage() {
  const { t } = useTranslation()
  const { id } = useParams()
  const navigate = useNavigate()
  const path = '/orders/' + id
  const receipt = useStorefrontRequest<OrderResult & OrderBalance & { payment_status: string; can_cancel: boolean; address: AddressDraft; items: { id: number; name: string; quantity: number; price_paise: number }[] }>(path)
  const order = receipt.data
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const action = async (type: 'cancel' | 'reorder') => {
    if (type === 'cancel' && !window.confirm(t('confirmCancel'))) return
    setPending(true)
    setError('')
    try {
      await api(path + '/' + type, { method: 'POST' })
      if (type === 'cancel') receipt.retry()
      else {
        await refreshCart()
        navigate('/cart')
      }
    } catch (err) { setError((err as Error).message) } finally { setPending(false) }
  }
  return (
    <main>
      <Link className="back-link" to="/account/orders"><ArrowLeft size={18} aria-hidden="true" />{t('orderHistory')}</Link>
      <div className="page-title"><h1>{t('receipt')}</h1></div>
      <StorefrontStatus {...receipt} />
      {error && <p className="error-message" role="alert">{error}</p>}
      {order && <section className="form-card">
        <h2>{order.order_number}</h2>
        <p>{t('statuses.' + order.status)} · {t('paymentStatuses.' + order.payment_status)}</p>
        <p>{[order.address.recipient_name, order.address.village, order.address.landmark, order.address.pin_code].filter(Boolean).join(' · ')}</p>
        <ul className="review-items">{order.items.map(item => <li key={item.id}><span>{item.name} × {item.quantity}</span><span>₹{(item.price_paise * item.quantity / 100).toFixed(2)}</span></li>)}</ul>
        <QuoteSummary quote={order} />
        {order.refunded_paise > 0 && <dl className="quote-summary">
          <div><dt>{t('receivedAmount')}</dt><dd>₹{(order.received_paise / 100).toFixed(2)}</dd></div>
          <div><dt>{t('refundedAmount')}</dt><dd>₹{(order.refunded_paise / 100).toFixed(2)}</dd></div>
          <div><dt>{t('adjustedTotal')}</dt><dd>₹{(order.adjusted_total_paise / 100).toFixed(2)}</dd></div>
          <div><dt>{t('outstandingAmount')}</dt><dd>₹{(order.outstanding_paise / 100).toFixed(2)}</dd></div>
        </dl>}
        <button className="primary-button" type="button" disabled={pending} onClick={() => void action('reorder')}>{t('reorder')}</button>
        {order.can_cancel && <button className="icon-button" type="button" disabled={pending} onClick={() => void action('cancel')}>{t('cancelOrder')}</button>}
      </section>}
    </main>
  )
}

function PageMetadata() {
  const { t, i18n } = useTranslation()
  const { pathname } = useLocation()
  const section = pathname.split('/')[1]
  const titles: Record<string, string> = { cart: 'cart', categories: 'categories', products: 'products', login: 'login', 'verify-email': 'login', checkout: 'checkout', account: 'accountDetails', admin: 'adminTitle', shopkeeper: 'shopkeeperTitle' }
  const title = pathname.startsWith('/account/orders/') ? 'receipt' : pathname === '/account/orders' ? 'orderHistory' : titles[section] || 'notFound'
  useEffect(() => {
    document.documentElement.lang = i18n.language
    document.title = section ? `${t(title)} | ${t('brand')}` : t('brand')
  }, [i18n.language, section, t, title])
  return null
}

function NotFoundPage() {
  const { t } = useTranslation()
  return <main><div className="empty-state"><h1>{t('notFound')}</h1><Link className="primary-button" to="/">{t('home')}</Link></div></main>
}

export default function App() {
  const session = useStore(s => s.session)
  useEffect(() => {
    const controller = new AbortController()
    void loadSession(controller.signal)
    return () => controller.abort()
  }, [])
  useEffect(() => {
    if (!canUseCart(session)) return
    const controller = new AbortController()
    void refreshCart(controller.signal)
    return () => controller.abort()
  }, [session])
  return (
    <BrowserRouter>
      <PageMetadata />
      <Header />
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/categories" element={<CategoriesPage />} />
        <Route path="/categories/:slug" element={<CategoryPage />} />
        <Route path="/products/:slug" element={<ProductPage />} />
        <Route path="/cart" element={<ProtectedRoute role="customer" allowGuest><CartPage /></ProtectedRoute>} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/verify-email" element={<LoginPage />} />
        <Route path="/checkout" element={<ProtectedRoute role="customer"><CheckoutPage /></ProtectedRoute>} />
        <Route path="/account" element={<ProtectedRoute><AccountPage /></ProtectedRoute>} />
        <Route path="/account/orders" element={<ProtectedRoute role="customer"><OrdersPage /></ProtectedRoute>} />
        <Route path="/account/orders/:id" element={<ProtectedRoute role="customer"><ReceiptPage /></ProtectedRoute>} />
        <Route path="/admin/*" element={<ProtectedRoute role="admin"><AdminPortal request={api} /></ProtectedRoute>} />
        <Route path="/shopkeeper/*" element={<ProtectedRoute role="shopkeeper"><OwnerPortal request={shopkeeperApi} operationKey={createIdempotencyKey} /></ProtectedRoute>} />
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
      <BottomNav />
    </BrowserRouter>
  )
}
