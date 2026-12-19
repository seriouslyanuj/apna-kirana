import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, NavLink, useParams } from 'react-router-dom'
import { useTranslation } from 'react-i18next'

type Request = (path: string, options?: RequestInit) => Promise<unknown>
type Product = {
  id: number; name_en: string; name_hi: string; sku: string; category_id: number; pack_size: string; unit: string
  price_paise: number; mrp_paise: number | null; purchase_cost_paise: number | null; brand: string | null
  stock: number; reserved: number; available: number; status: 'draft' | 'published'; image_url: string | null
  low_stock_threshold: number; barcode: string | null; is_featured: boolean; search_aliases: string | null
  description_en: string | null; description_hi: string | null
}
type Category = { id: number; name_en: string; name_hi: string; is_active: boolean; is_featured: boolean; display_order: number; image_url: string | null }
type Order = {
  id: number; order_number: string; status: string; payment_status: string; delivery_date: string
  total_paise: number; adjusted_total_paise: number; received_paise: number; refunded_paise: number; outstanding_paise: number; available_transitions: string[]
}
type Refund = { id: number; receipt_id: number | null; amount_paise: number; method: string; reason: string | null; reference: string | null; status: 'PENDING' | 'CONFIRMED' | 'CANCELLED' }
type RefundOptions = {
  receipts: { id: number; method: string; amount_paise: number; refundable_paise: number }[]
  pending_refund: Refund | null
  history: Refund[]
}
type Delivery = {
  batch: { id: number; status: string; delivery_date: string } | null
  stops: { sequence: number; order_id: number; order_number: string; status: string; recipient: string; phone: string; village: string; landmark: string | null; latitude: number | null; longitude: number | null }[]
  picking: { sku: string; name: string; pack_size: string; unit: string; quantity: number }[]
}

const copy = {
  en: {
    dashboard: 'Dashboard', catalogue: 'Products', orders: 'Orders', inventory: 'Inventory', delivery: 'Delivery', settings: 'Shop settings',
    search: 'Search products or SKU', englishName: 'English name', hindiName: 'Hindi name', category: 'Category', choose: 'Choose…',
    pack: 'Pack size', unit: 'Unit', price: 'Selling price (₹)', mrp: 'MRP (₹)', cost: 'Purchase cost (₹)', quantity: 'Quantity',
    stock: 'Physical stock', reserved: 'Reserved', available: 'Available', threshold: 'Low-stock threshold', photo: 'Product photo', camera: 'Take a photo', gallery: 'Choose a file',
    productPhoto: 'Product photo preview', save: 'Save', saved: 'Saved.', edit: 'Edit', add: 'Add product', cancel: 'Cancel',
    draft: 'Draft', published: 'Published', brand: 'Brand', barcode: 'Barcode', featured: 'Feature on storefront',
    aliases: 'Search aliases, including Roman Hindi', descriptionEn: 'English description', descriptionHi: 'Hindi description',
    categories: 'Categories', newCategory: 'Add category', active: 'Active', archived: 'Archived', displayOrder: 'Display order',
    picking: 'Picking list', print: 'Print picking list and stops', earlier: 'Move earlier', later: 'Move later', pendingStop: 'Awaiting dispatch',
    noProducts: 'No products yet.', noOrders: 'No orders found.', changeStock: 'Record stock movement', restock: 'Restock', sale: 'Shop sale', damaged: 'Damaged', expired: 'Expired',
    status: 'Status', received: 'Received', refunded: 'Refunded', outstanding: 'Outstanding', paidNet: 'Net collections', any: 'All statuses',
    collection: 'Record collection', refund: 'Record refund', paymentMethod: 'Payment method', cash: 'Cash', upi: 'UPI', reference: 'Reference (optional)',
    amount: 'Amount (₹)', reason: 'Reason', confirmRefund: 'Confirm this refund after returning the money to the customer?',
    originalPayment: 'Original payment', prepareRefund: 'Prepare refund', confirmPayout: 'Confirm payout', cancelRefund: 'Cancel pending refund',
    confirmCancelRefund: 'Cancel this refund? Only cancel when the money has not been returned.', refundPending: 'Payout pending', refundHistory: 'Refund history',
    refundPaid: 'Paid', refundCancelled: 'Cancelled', refundedOrderTotal: 'Adjusted order total', upiPayoutReference: 'UPI payout reference',
    refundInstructions: 'Return the money once, then confirm the payout. If the result is uncertain, check the original transfer.',
    noRefundablePayment: 'This order has no refundable payment.', refundable: 'Refundable',
    confirmReceipt: 'Confirm that you have received this payment?', date: 'Delivery date', noBatch: 'No delivery batch for this date.',
    prepare: 'Create batch from packed orders', start: 'Start delivery', close: 'Close batch', dispatch: 'Dispatch stop',
    failed: 'Mark failed', failureReason: 'Delivery failure reason', call: 'Call customer', map: 'Open directions',
    shopName: 'Shop name', shopPhone: 'Shop phone', village: 'Village', areas: 'Delivery villages (comma-separated)', pins: 'Delivery PIN codes (comma-separated)',
    opening: 'Opening time', closing: 'Closing time', cutoff: 'Order cutoff', windowStart: 'Delivery start', windowEnd: 'Delivery end',
    capacity: 'Daily order limit', fee: 'Delivery fee (₹)', minimum: 'Minimum order (₹)', free: 'Free delivery threshold (₹)', enabled: 'Enable online ordering',
    invalidMoney: 'Enter a valid amount with up to two decimal places.', retryOperation: 'The result is uncertain. Retry the same details to check the saved operation.',
    totalOrders: 'Orders', lowStock: 'Products low on stock', stockSaved: 'Stock movement recorded.', receiptSaved: 'Payment record saved.',
    reconciliation: 'Daily cash and UPI reconciliation', accountingDate: 'Collection date', days: 'Open days', holidays: 'Holidays (YYYY-MM-DD, comma-separated)',
  },
  hi: {
    dashboard: 'डैशबोर्ड', catalogue: 'सामान', orders: 'ऑर्डर', inventory: 'स्टॉक', delivery: 'डिलीवरी', settings: 'दुकान की सेटिंग',
    search: 'सामान या SKU खोजें', englishName: 'अंग्रेज़ी नाम', hindiName: 'हिंदी नाम', category: 'श्रेणी', choose: 'चुनें…',
    pack: 'पैक का आकार', unit: 'इकाई', price: 'बिक्री मूल्य (₹)', mrp: 'अधिकतम खुदरा मूल्य (₹)', cost: 'खरीद मूल्य (₹)', quantity: 'मात्रा',
    stock: 'कुल स्टॉक', reserved: 'आरक्षित', available: 'उपलब्ध', threshold: 'कम स्टॉक की सीमा', photo: 'सामान की फोटो', camera: 'फोटो लें', gallery: 'फ़ाइल चुनें',
    productPhoto: 'सामान की फोटो का पूर्वावलोकन', save: 'सहेजें', saved: 'सहेज दिया गया।', edit: 'बदलें', add: 'नया सामान जोड़ें', cancel: 'रद्द करें',
    draft: 'ड्राफ़्ट', published: 'प्रकाशित', brand: 'ब्रांड', barcode: 'बारकोड', featured: 'दुकान के मुखपृष्ठ पर दिखाएँ',
    aliases: 'खोज के नाम, रोमन हिंदी सहित', descriptionEn: 'अंग्रेज़ी विवरण', descriptionHi: 'हिंदी विवरण',
    categories: 'श्रेणियाँ', newCategory: 'श्रेणी जोड़ें', active: 'सक्रिय', archived: 'संग्रहित', displayOrder: 'दिखाने का क्रम',
    picking: 'सामान चुनने की सूची', print: 'सामान और डिलीवरी की सूची प्रिंट करें', earlier: 'पहले करें', later: 'बाद में करें', pendingStop: 'भेजना बाकी है',
    noProducts: 'अभी कोई सामान नहीं है।', noOrders: 'कोई ऑर्डर नहीं मिला।', changeStock: 'स्टॉक बदलाव दर्ज करें', restock: 'स्टॉक जोड़ें', sale: 'दुकान में बिक्री', damaged: 'खराब सामान', expired: 'समाप्ति तिथि पार',
    status: 'स्थिति', received: 'प्राप्त राशि', refunded: 'लौटाई गई राशि', outstanding: 'बकाया', paidNet: 'शुद्ध प्राप्त राशि', any: 'सभी स्थितियाँ',
    collection: 'भुगतान दर्ज करें', refund: 'रिफंड दर्ज करें', paymentMethod: 'भुगतान का तरीका', cash: 'नकद', upi: 'यूपीआई', reference: 'संदर्भ (वैकल्पिक)',
    amount: 'राशि (₹)', reason: 'कारण', confirmRefund: 'क्या ग्राहक को पैसे वापस कर दिए गए हैं?', confirmReceipt: 'क्या भुगतान मिल गया है?',
    originalPayment: 'मूल भुगतान', prepareRefund: 'रिफंड तैयार करें', confirmPayout: 'भुगतान की पुष्टि करें', cancelRefund: 'लंबित रिफंड रद्द करें',
    confirmCancelRefund: 'रिफंड रद्द करें? पैसे वापस न किए हों तभी रद्द करें।', refundPending: 'रिफंड भुगतान बाकी', refundHistory: 'रिफंड का इतिहास',
    refundPaid: 'राशि लौटा दी गई', refundCancelled: 'रद्द', refundedOrderTotal: 'समायोजित ऑर्डर राशि', upiPayoutReference: 'यूपीआई रिफंड संदर्भ',
    refundInstructions: 'राशि एक बार लौटाएँ, फिर पुष्टि करें। स्थिति तय न हो तो मूल लेन-देन जाँचें।',
    noRefundablePayment: 'इस ऑर्डर में लौटाने योग्य भुगतान नहीं है।', refundable: 'लौटाने योग्य राशि',
    date: 'डिलीवरी की तारीख', noBatch: 'इस तारीख के लिए कोई डिलीवरी बैच नहीं है।', prepare: 'पैक किए ऑर्डर का बैच बनाएँ', start: 'डिलीवरी शुरू करें', close: 'बैच बंद करें', dispatch: 'डिलीवरी के लिए भेजें',
    failed: 'डिलीवरी असफल दर्ज करें', failureReason: 'डिलीवरी असफल होने का कारण', call: 'ग्राहक को कॉल करें', map: 'रास्ता देखें',
    shopName: 'दुकान का नाम', shopPhone: 'दुकान का फ़ोन', village: 'गाँव', areas: 'डिलीवरी वाले गाँव (अल्पविराम से अलग)', pins: 'डिलीवरी पिन कोड (अल्पविराम से अलग)',
    opening: 'खुलने का समय', closing: 'बंद होने का समय', cutoff: 'ऑर्डर का अंतिम समय', windowStart: 'डिलीवरी शुरू', windowEnd: 'डिलीवरी समाप्त',
    capacity: 'दैनिक ऑर्डर सीमा', fee: 'डिलीवरी शुल्क (₹)', minimum: 'न्यूनतम ऑर्डर (₹)', free: 'मुफ़्त डिलीवरी की सीमा (₹)', enabled: 'ऑनलाइन ऑर्डर चालू करें',
    invalidMoney: 'दो दशमलव अंकों तक की सही राशि लिखें।', retryOperation: 'नतीजा स्पष्ट नहीं है। उसी जानकारी के साथ फिर से जाँचें।',
    totalOrders: 'ऑर्डर', lowStock: 'कम स्टॉक वाला सामान', stockSaved: 'स्टॉक बदलाव दर्ज किया गया।', receiptSaved: 'भुगतान का रिकॉर्ड सहेजा गया।',
    reconciliation: 'दैनिक नकद और यूपीआई का हिसाब', accountingDate: 'भुगतान की तारीख', days: 'दुकान खुलने के दिन', holidays: 'छुट्टियाँ (YYYY-MM-DD, अल्पविराम से अलग)',
  },
}

function useOwnerCopy() {
  const { t, i18n } = useTranslation()
  return { t, text: copy[i18n.language === 'hi' ? 'hi' : 'en'], isHindi: i18n.language === 'hi' }
}

function rupees(value: number) { return '₹' + (value / 100).toFixed(2) }
function toPaise(value: string) {
  if (!/^\d{1,7}(?:\.\d{1,2})?$/.test(value)) throw new Error('invalidMoney')
  const [whole, fraction = ''] = value.split('.')
  return Number(whole) * 100 + Number(fraction.padEnd(2, '0'))
}
function getText(form: FormData, key: string) { return String(form.get(key) || '').trim() }
function optionalMoney(form: FormData, key: string) {
  const value = getText(form, key)
  return value ? toPaise(value) : null
}

function useResource<T>(request: Request, path: string) {
  const [version, setVersion] = useState(0)
  const [result, setResult] = useState<{ path: string; version: number; data?: T; error?: string }>()
  useEffect(() => {
    const controller = new AbortController()
    request(path, { signal: controller.signal, cache: 'no-store' }).then(data => {
      if (!controller.signal.aborted) setResult({ path, version, data: data as T })
    }).catch((error: Error) => {
      if (!controller.signal.aborted) setResult({ path, version, error: error.message })
    })
    return () => controller.abort()
  }, [path, request, version])
  const reload = () => setVersion(value => value + 1)
  return { loading: result?.path !== path || result.version !== version, data: result?.path === path ? result.data : undefined, error: result?.version === version && result.path === path ? result.error : undefined, reload }
}

function ResourceStatus({ loading, error, reload }: { loading: boolean; error?: string; reload: () => void }) {
  const { t } = useTranslation()
  if (error) return <div className="error-message"><p role="alert">{error}</p><button className="icon-button" type="button" onClick={reload}>{t('retry')}</button></div>
  return loading ? <p role="status">{t('loading')}</p> : null
}

function useOperationKey(makeKey: () => string) {
  const previous = useRef<{ input: string; key: string } | null>(null)
  return {
    for: (details: object) => {
      const input = JSON.stringify(details)
      if (previous.current?.input !== input) previous.current = { input, key: makeKey() }
      return previous.current.key
    },
    reset: () => { previous.current = null },
  }
}

function ProductForm({ request, categories, product, onClose, onSave }: { request: Request; categories: Category[]; product?: Product; onClose: () => void; onSave: () => void }) {
  const { t, text, isHindi } = useOwnerCopy()
  const [photo, setPhoto] = useState<File | null>(null)
  const [preview, setPreview] = useState('')
  const [savedPhoto, setSavedPhoto] = useState(product?.image_url || null)
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  useEffect(() => {
    if (!photo) return
    const objectUrl = URL.createObjectURL(photo)
    queueMicrotask(() => setPreview(objectUrl))
    return () => URL.revokeObjectURL(objectUrl)
  }, [photo])
  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setPending(true)
    setError('')
    try {
      const data = {
        name_en: getText(form, 'name_en'), name_hi: getText(form, 'name_hi') || null,
        category_id: Number(form.get('category_id')), pack_size: getText(form, 'pack_size'), unit: getText(form, 'unit'),
        price_paise: toPaise(getText(form, 'price')), mrp_paise: optionalMoney(form, 'mrp'), purchase_cost_paise: optionalMoney(form, 'cost'),
        status: getText(form, 'status'), brand: getText(form, 'brand') || null, barcode: getText(form, 'barcode') || null,
        search_aliases: getText(form, 'search_aliases') || null, description_en: getText(form, 'description_en') || null, description_hi: getText(form, 'description_hi') || null,
        is_featured: form.has('is_featured'), low_stock_threshold: Number(form.get('low_stock_threshold')),
      }
      let image = savedPhoto
      if (photo) {
        const upload = new FormData()
        upload.append('file', photo)
        image = (await request('/admin/product-images', { method: 'POST', body: upload }) as { image_url: string }).image_url
        setSavedPhoto(image)
        setPhoto(null)
      }
      const payload = product ? data : { ...data, stock: Number(form.get('stock')) }
      await request(product ? '/admin/products/' + product.id : '/admin/products', { method: product ? 'PUT' : 'POST', body: JSON.stringify({ ...payload, image_url: image }) })
      onSave()
    } catch (err) {
      setError(err instanceof Error && err.message !== 'invalidMoney' ? err.message : text.invalidMoney)
    } finally { setPending(false) }
  }
  return (
    <form className="form-card owner-form" onSubmit={submit}>
      <h2>{product ? text.edit + ' · ' + product.sku : text.add}</h2>
      {error && <p className="error-message" role="alert">{error}</p>}
      <fieldset className="address-fields" disabled={pending}>
        <label>{text.englishName}<input name="name_en" required maxLength={255} defaultValue={product?.name_en} /></label>
        <label>{text.hindiName}<input name="name_hi" maxLength={255} defaultValue={product?.name_hi} /></label>
        <label>{text.category}<select name="category_id" required defaultValue={product?.category_id || ''}><option value="">{text.choose}</option>{categories.map(category => <option value={category.id} key={category.id}>{isHindi ? category.name_hi : category.name_en}</option>)}</select></label>
        <label>{text.brand}<input name="brand" maxLength={255} defaultValue={product?.brand || ''} /></label>
        <label>{text.aliases}<input name="search_aliases" maxLength={500} defaultValue={product?.search_aliases || ''} /></label>
        <label>{text.descriptionEn}<textarea name="description_en" maxLength={2000} defaultValue={product?.description_en || ''} /></label>
        <label>{text.descriptionHi}<textarea name="description_hi" maxLength={2000} defaultValue={product?.description_hi || ''} /></label>
        <label>{text.pack}<input name="pack_size" required maxLength={64} defaultValue={product?.pack_size} /></label>
        <label>{text.unit}<select name="unit" defaultValue={product?.unit || 'packet'}>{['piece', 'packet', 'bottle', 'box', 'dozen', 'g', 'kg', 'ml', 'litre'].map(unit => <option key={unit}>{unit}</option>)}</select></label>
        <label>{text.price}<input name="price" inputMode="decimal" required defaultValue={product ? (product.price_paise / 100).toFixed(2) : ''} /></label>
        <label>{text.mrp}<input name="mrp" inputMode="decimal" defaultValue={product?.mrp_paise != null ? product.mrp_paise / 100 : ''} /></label>
        <label>{text.cost}<input name="cost" inputMode="decimal" defaultValue={product?.purchase_cost_paise != null ? product.purchase_cost_paise / 100 : ''} /></label>
        {!product && <label>{text.stock}<input name="stock" type="number" min={0} step={1} required defaultValue={0} /></label>}
        <label>{text.threshold}<input name="low_stock_threshold" type="number" min={0} required defaultValue={product?.low_stock_threshold ?? 5} /></label>
        <label>{text.barcode}<input name="barcode" maxLength={64} defaultValue={product?.barcode || ''} /></label>
        <div className="owner-photo">
          <strong>{text.photo}</strong>
          {(photo && preview || savedPhoto) && <img src={photo && preview || savedPhoto || ''} alt={text.productPhoto} />}
          <label>{text.camera}<input type="file" accept="image/jpeg,image/png,image/webp" capture="environment" onChange={event => { setPreview(''); setPhoto(event.target.files?.[0] || null) }} /></label>
          <label>{text.gallery}<input type="file" accept="image/jpeg,image/png,image/webp" onChange={event => { setPreview(''); setPhoto(event.target.files?.[0] || null) }} /></label>
        </div>
        <label>{text.status}<select name="status" defaultValue={product?.status || 'draft'}><option value="draft">{text.draft}</option><option value="published">{text.published}</option></select></label>
        <label className="owner-check"><input type="checkbox" name="is_featured" defaultChecked={product?.is_featured} />{text.featured}</label>
        <button className="primary-button" type="submit">{pending ? t('processing') : text.save}</button>
        <button className="icon-button" type="button" onClick={onClose}>{text.cancel}</button>
      </fieldset>
    </form>
  )
}

function Products({ request, operationKey, inventory }: { request: Request; operationKey: () => string; inventory: boolean }) {
  const { text, isHindi } = useOwnerCopy()
  const products = useResource<Product[]>(request, '/admin/products')
  const categories = useResource<Category[]>(request, '/categories')
  const [search, setSearch] = useState('')
  const [selection, setSelection] = useState<Product | 'new' | null>(null)
  const [message, setMessage] = useState('')
  const visible = products.data?.filter(product => [product.name_en, product.name_hi, product.sku].some(value => value.toLowerCase().includes(search.trim().toLowerCase())))
  return <>
    <ResourceStatus {...products} />
    {message && <p className="notice" role="status">{message}</p>}
    <div className="owner-actions">
      <label>{text.search}<input type="search" value={search} onChange={event => setSearch(event.target.value)} /></label>
      {!inventory && <button className="primary-button" type="button" onClick={() => setSelection('new')}>{text.add}</button>}
    </div>
    {selection && !inventory && <>
      <ResourceStatus {...categories} />
      {categories.data && <ProductForm key={selection === 'new' ? 'new' : selection.id} request={request} categories={categories.data} product={selection === 'new' ? undefined : selection} onClose={() => setSelection(null)} onSave={() => { setSelection(null); products.reload(); setMessage(text.saved) }} />}
    </>}
    {selection && selection !== 'new' && inventory && <StockForm key={selection.id} request={request} operationKey={operationKey} product={selection} onSave={() => { setSelection(null); products.reload(); setMessage(text.stockSaved) }} />}
    {visible && !visible.length && <p>{text.noProducts}</p>}
    <div className="admin-list">{visible?.map(product => (
      <article className="admin-row" key={product.id}>
        <div><strong>{isHindi ? product.name_hi : product.name_en}</strong><p>{product.sku} · {product.pack_size} {product.unit} · {rupees(product.price_paise)}</p>
          <small>{text[product.status]} · {text.stock} {product.stock} · {text.reserved} {product.reserved} · {text.available} {product.available}</small></div>
        <button className="icon-button" type="button" onClick={() => { setSelection(product); setMessage('') }}>{inventory ? text.changeStock : text.edit}</button>
      </article>
    ))}</div>
  </>
}

function Categories({ request }: { request: Request }) {
  const { t, text, isHindi } = useOwnerCopy()
  const categories = useResource<Category[]>(request, '/admin/categories')
  const [selection, setSelection] = useState<Category | 'new' | null>(null)
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const selected = selection === 'new' ? null : selection
  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setPending(true)
    setError('')
    try {
      let image = selected?.image_url || null
      const photo = form.get('image')
      if (photo instanceof File && photo.size) {
        const upload = new FormData()
        upload.append('file', photo)
        image = (await request('/admin/product-images', { method: 'POST', body: upload }) as { image_url: string }).image_url
      }
      const data = { name_en: getText(form, 'name_en'), name_hi: getText(form, 'name_hi'), image_url: image, display_order: Number(form.get('display_order')), is_active: form.has('active'), is_featured: form.has('featured') }
      await request(selected ? '/admin/categories/' + selected.id : '/admin/categories', { method: selected ? 'PUT' : 'POST', body: JSON.stringify(data) })
      setSelection(null)
      categories.reload()
    } catch (err) { setError((err as Error).message) } finally { setPending(false) }
  }
  return <>
    <ResourceStatus {...categories} />
    <button className="primary-button" type="button" disabled={pending} onClick={() => { setSelection('new'); setError('') }}>{text.newCategory}</button>
    {error && <p className="error-message" role="alert">{error}</p>}
    {selection && <form key={selected?.id || 'new'} className="form-card owner-form" onSubmit={submit}>
      <label>{text.englishName}<input name="name_en" defaultValue={selected?.name_en} maxLength={255} required /></label>
      <label>{text.hindiName}<input name="name_hi" defaultValue={selected?.name_hi} maxLength={255} required /></label>
      <label>{text.displayOrder}<input name="display_order" type="number" min={0} defaultValue={selected?.display_order || 0} required /></label>
      <label>{text.gallery}<input name="image" type="file" accept="image/jpeg,image/png,image/webp" /></label>
      <label className="owner-check"><input type="checkbox" name="active" defaultChecked={selected?.is_active ?? true} />{text.active}</label>
      <label className="owner-check"><input type="checkbox" name="featured" defaultChecked={selected?.is_featured} />{text.featured}</label>
      <button className="primary-button" type="submit" disabled={pending}>{pending ? t('processing') : text.save}</button>
      <button className="icon-button" type="button" disabled={pending} onClick={() => setSelection(null)}>{text.cancel}</button>
    </form>}
    <div className="admin-list">{categories.data?.map(category => <article className="admin-row" key={category.id}>
      <div><strong>{isHindi ? category.name_hi : category.name_en}</strong><p>{category.is_active ? text.active : text.archived}</p></div>
      <button className="icon-button" type="button" disabled={pending} onClick={() => { setSelection(category); setError('') }}>{text.edit}</button>
    </article>)}</div>
  </>
}

function StockForm({ request, operationKey, product, onSave }: { request: Request; operationKey: () => string; product: Product; onSave: () => void }) {
  const { t, text } = useOwnerCopy()
  const operation = useOperationKey(operationKey)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const payload = { product_id: product.id, quantity: Number(form.get('quantity')), reason: getText(form, 'reason') }
    setError('')
    setPending(true)
    try {
      await request('/admin/inventory/adjustments', { method: 'POST', body: JSON.stringify({ ...payload, operation_key: operation.for(payload) }) })
      onSave()
    } catch (err) { setError((err as Error).message) } finally { setPending(false) }
  }
  return <form className="form-card" onSubmit={submit}>
    <h2>{product.sku} · {text.changeStock}</h2>
    <label>{text.reason}<select name="reason"><option value="restock">{text.restock}</option><option value="sale">{text.sale}</option><option value="damaged">{text.damaged}</option><option value="expired">{text.expired}</option></select></label>
    <label>{text.quantity}<input name="quantity" type="number" min={1} step={1} required /></label>
    {error && <p className="error-message" role="alert">{error}</p>}
    <button className="primary-button" type="submit" disabled={pending}>{pending ? t('processing') : text.save}</button>
  </form>
}

function PaymentForm({ request, operationKey, order, onSave }: { request: Request; operationKey: () => string; order: Order; onSave: () => void }) {
  const { t, text } = useOwnerCopy()
  const operation = useOperationKey(operationKey)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setError('')
    try {
      const amount = toPaise(getText(form, 'amount'))
      if (!amount || amount > order.outstanding_paise) throw new Error('invalidMoney')
      if (!window.confirm(text.confirmReceipt)) return
      setPending(true)
      const payload = { amount_paise: amount, method: getText(form, 'method'), reference: getText(form, 'reference') || null }
      await request(`/shopkeeper/orders/${order.id}/payments`, { method: 'POST', body: JSON.stringify({ ...payload, operation_key: operation.for(payload) }) })
      onSave()
    } catch (err) { setError(err instanceof Error && err.message !== 'invalidMoney' ? err.message : text.invalidMoney) } finally { setPending(false) }
  }
  return <form className="form-card" onSubmit={submit}>
    <h3>{order.order_number} · {text.collection}</h3>
    <label>{text.amount}<input name="amount" inputMode="decimal" required /></label>
    <label>{text.paymentMethod}<select name="method"><option value="cash">{text.cash}</option><option value="upi">{text.upi}</option></select></label>
    <label>{text.reference}<input name="reference" maxLength={255} /></label>
    {error && <p className="error-message" role="alert">{error}</p>}
    <button className="primary-button" type="submit" disabled={pending}>{pending ? t('processing') : text.save}</button>
  </form>
}

function RefundForm({ request, operationKey, order, onSave }: { request: Request; operationKey: () => string; order: Order; onSave: () => void }) {
  const { t, text } = useOwnerCopy()
  const path = `/shopkeeper/orders/${order.id}/refunds`
  const options = useResource<RefundOptions>(request, path)
  const operation = useOperationKey(operationKey)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')
  const pending = options.data?.pending_refund
  const receipts = options.data?.receipts.filter(receipt => receipt.refundable_paise > 0) ?? []
  const methodLabel = (method: string) => method === 'upi' ? text.upi : method === 'cash' ? text.cash : method
  const prepare = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setError('')
    setSending(true)
    try {
      const receiptId = Number(form.get('receipt_id'))
      const amount = toPaise(getText(form, 'amount'))
      const receipt = receipts.find(receipt => receipt.id === receiptId)
      if (!receipt || !amount || amount > receipt.refundable_paise) throw new Error('invalidMoney')
      const payload = { receipt_id: receiptId, amount_paise: amount, method: getText(form, 'method'), reason: getText(form, 'reason') }
      await request(path, { method: 'POST', body: JSON.stringify({ ...payload, operation_key: operation.for(payload) }) })
      options.reload()
    } catch (err) {
      if (err instanceof Error && err.message === 'invalidMoney') setError(text.invalidMoney)
      else {
        setError((err as Error).message)
        options.reload()
      }
    } finally { setSending(false) }
  }

  const finish = async (action: 'confirm' | 'cancel', reference?: string) => {
    if (!pending || !window.confirm(action === 'confirm' ? text.confirmRefund : text.confirmCancelRefund)) return
    setError('')
    setSending(true)
    try {
      await request(`${path}/${pending.id}/${action}`, { method: 'POST', body: JSON.stringify({ reference: reference || null }) })
      onSave()
    } catch (err) {
      setError((err as Error).message)
      options.reload()
    } finally { setSending(false) }
  }

  return <section className="form-card refund-card">
    <h3>{order.order_number} · {text.refund}</h3>
    <ResourceStatus {...options} />
    {error && <p className="error-message" role="alert">{error}</p>}
    {pending && <form onSubmit={event => {
      event.preventDefault()
      void finish('confirm', getText(new FormData(event.currentTarget), 'reference'))
    }}>
      <p><strong>{text.refundPending}</strong> · #{pending.id} · {rupees(pending.amount_paise)} · {methodLabel(pending.method)}</p>
      <p>{pending.reason}</p>
      <p>{text.refundInstructions}</p>
      <label>{pending.method === 'upi' ? text.upiPayoutReference : text.reference}<input name="reference" required={pending.method === 'upi'} maxLength={255} /></label>
      <div className="owner-actions">
        <button className="primary-button" type="submit" disabled={sending || options.loading}>{text.confirmPayout}</button>
        <button className="icon-button" type="button" disabled={sending || options.loading} onClick={() => void finish('cancel')}>{text.cancelRefund}</button>
      </div>
    </form>}
    {options.data && !pending && (receipts.length ? <form onSubmit={prepare}>
      <label>{text.originalPayment}<select name="receipt_id" defaultValue="" required>
        <option value="" disabled>{text.choose}</option>
        {receipts.map(receipt => <option key={receipt.id} value={receipt.id}>#{receipt.id} · {methodLabel(receipt.method)} · {rupees(receipt.amount_paise)} · {text.refundable} {rupees(receipt.refundable_paise)}</option>)}
      </select></label>
      <label>{text.amount}<input name="amount" inputMode="decimal" required /></label>
      <label>{text.paymentMethod}<select name="method"><option value="cash">{text.cash}</option><option value="upi">{text.upi}</option></select></label>
      <label>{text.reason}<textarea name="reason" maxLength={500} required /></label>
      <button className="primary-button" type="submit" disabled={sending || options.loading}>{sending ? t('processing') : text.prepareRefund}</button>
    </form> : <p>{text.noRefundablePayment}</p>)}
    {!!options.data?.history.length && <div>
      <h4>{text.refundHistory}</h4>
      <ul>{options.data.history.map(refund => <li key={refund.id}>
        #{refund.id} · {rupees(refund.amount_paise)} · {refund.status === 'CONFIRMED' ? text.refundPaid : text.refundCancelled}
        {refund.reference && ` · ${refund.reference}`}
      </li>)}</ul>
    </div>}
  </section>
}

function OrderTotals({ orders }: { orders: Order[] }) {
  const { text } = useOwnerCopy()
  const sums = orders.reduce((totals, order) => ({ received: totals.received + order.received_paise, refunded: totals.refunded + order.refunded_paise, outstanding: totals.outstanding + order.outstanding_paise }), { received: 0, refunded: 0, outstanding: 0 })
  return <dl className="stat-grid">
    <div><dt>{text.received}</dt><dd>{rupees(sums.received)}</dd></div>
    <div><dt>{text.refunded}</dt><dd>{rupees(sums.refunded)}</dd></div>
    <div><dt>{text.paidNet}</dt><dd>{rupees(sums.received - sums.refunded)}</dd></div>
    <div><dt>{text.outstanding}</dt><dd>{rupees(sums.outstanding)}</dd></div>
  </dl>
}

function Orders({ request, operationKey }: { request: Request; operationKey: () => string }) {
  const { t, text } = useOwnerCopy()
  const orders = useResource<Order[]>(request, '/admin/orders')
  const [payment, setPayment] = useState<{ order: Order; refund: boolean } | null>(null)
  const [filter, setFilter] = useState('')
  const [date, setDate] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const update = async (order: Order, status: string) => {
    setPending(true)
    setError('')
    try {
      await request(`/admin/orders/${order.id}/status`, { method: 'POST', body: JSON.stringify({ status }) })
      orders.reload()
    } catch (err) { setError((err as Error).message) } finally { setPending(false) }
  }
  const statuses = [...new Set(orders.data?.map(order => order.status))]
  const visible = orders.data?.filter(order => (!filter || order.status === filter) && (!date || order.delivery_date === date))
  return <>
    <ResourceStatus {...orders} />
    {error && <p className="error-message" role="alert">{error}</p>}
    {message && <p className="notice" role="status">{message}</p>}
    <div className="owner-actions">
      <label>{text.status}<select value={filter} onChange={event => setFilter(event.target.value)}><option value="">{text.any}</option>{statuses.map(status => <option key={status} value={status}>{t('statuses.' + status)}</option>)}</select></label>
      <label>{text.date}<input type="date" value={date} onChange={event => setDate(event.target.value)} /></label>
    </div>
    {visible && <OrderTotals orders={visible} />}
    {payment && (payment.refund
      ? <RefundForm key={payment.order.id} request={request} operationKey={operationKey} order={payment.order} onSave={() => { setPayment(null); orders.reload(); setMessage(text.saved) }} />
      : <PaymentForm key={payment.order.id} request={request} operationKey={operationKey} order={payment.order} onSave={() => { setPayment(null); orders.reload(); setMessage(text.receiptSaved) }} />)}
    {visible && !visible.length && <p>{text.noOrders}</p>}
    <div className="admin-list">{visible?.map(order => (
      <article className="admin-row owner-order" key={order.id}>
        <div><strong>{order.order_number}</strong><p>{t('statuses.' + order.status)} · {order.delivery_date || '—'}</p><p>{rupees(order.total_paise)} · {t('paymentStatuses.' + order.payment_status)}</p>
          {order.refunded_paise > 0 && <small>{text.refundedOrderTotal} {rupees(order.adjusted_total_paise)} · </small>}
          <small>{text.outstanding} {rupees(order.outstanding_paise)}</small>
        </div>
        <div className="owner-actions">
          {order.available_transitions.filter(status => ['CONFIRMED', 'PACKING', 'READY_FOR_DELIVERY', 'CANCELLED'].includes(status)).map(status => (
            <button className="icon-button" type="button" key={status} disabled={pending || orders.loading} onClick={() => void update(order, status)}>{t('statuses.' + status)}</button>
          ))}
          {order.outstanding_paise > 0 && <button className="icon-button" type="button" onClick={() => { setPayment({ order, refund: false }); setMessage('') }}>{text.collection}</button>}
          {order.received_paise > 0 && <button className="icon-button" type="button" onClick={() => { setPayment({ order, refund: true }); setMessage('') }}>{text.refund}</button>}
        </div>
      </article>
    ))}</div>
  </>
}

function todayInIndia() {
  const parts = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata', year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(new Date())
  return ['year', 'month', 'day'].map(type => parts.find(part => part.type === type)?.value).join('-')
}

function DeliveryPage({ request }: { request: Request }) {
  const { t, text } = useOwnerCopy()
  const [date, setDate] = useState(todayInIndia)
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const delivery = useResource<Delivery>(request, '/admin/delivery/today?delivery_date=' + encodeURIComponent(date))
  const batch = delivery.data?.batch
  const update = async (path: string, body?: object) => {
    setPending(true)
    setError('')
    try {
      await request(path, { method: 'POST', body: body ? JSON.stringify(body) : undefined })
      delivery.reload()
    } catch (err) { setError((err as Error).message) } finally { setPending(false) }
  }
  const batchPath = `/admin/delivery/batches/${batch?.id}`
  const inactive = pending || delivery.loading
  const move = (index: number, direction: number) => {
    const orderIds = delivery.data?.stops.map(stop => stop.order_id)
    if (!orderIds?.[index + direction]) return
    const [id] = orderIds.splice(index, 1)
    orderIds.splice(index + direction, 0, id)
    void update(batchPath + '/sequence', { order_ids: orderIds })
  }
  return <>
    <div className="owner-actions"><label>{text.date}<input type="date" required value={date} onChange={event => { setDate(event.target.value); setError('') }} /></label></div>
    <ResourceStatus {...delivery} />
    {error && <p className="error-message" role="alert">{error}</p>}
    {delivery.data && !batch && <><p>{text.noBatch}</p><button className="primary-button" type="button" disabled={inactive || !date} onClick={() => void update('/admin/delivery/batches', { delivery_date: date })}>{text.prepare}</button></>}
    {batch?.status === 'PLANNED' && <button className="primary-button" type="button" disabled={inactive} onClick={() => void update(batchPath + '/start')}>{text.start}</button>}
    {batch?.status === 'STARTED' && <button className="primary-button" type="button" disabled={inactive || delivery.data?.stops.some(stop => !['DELIVERED', 'DELIVERY_FAILED', 'CANCELLED'].includes(stop.status))} onClick={() => void update(batchPath + '/complete')}>{text.close}</button>}
    {batch && <section className="picking-list">
      <h2>{text.picking} · {batch.delivery_date}</h2>
      <ul>{delivery.data?.picking.map(line => <li key={line.sku}>{line.quantity} × {line.name} · {line.pack_size} {line.unit} · {line.sku}</li>)}</ul>
      <button className="icon-button" type="button" onClick={() => window.print()}>{text.print}</button>
    </section>}
    <div className="delivery-stops">{delivery.data?.stops.map((stop, index, stops) => {
      const path = `/admin/orders/${stop.order_id}/status`
      const destination = stop.latitude == null || stop.longitude == null ? [stop.landmark, stop.village].filter(Boolean).join(', ') : `${stop.latitude},${stop.longitude}`
      return <article key={stop.order_id}>
        <div><strong>{stop.sequence}. {stop.recipient} · {stop.order_number}</strong><p>{stop.village}{stop.landmark ? ' · ' + stop.landmark : ''}</p><p>{t('statuses.' + stop.status, { defaultValue: text.pendingStop })}</p></div>
        {stop.phone && <a className="icon-button" href={'tel:' + stop.phone}>{text.call}</a>}
        {destination && <a className="icon-button" href={'https://www.google.com/maps/dir/?api=1&destination=' + encodeURIComponent(destination)} target="_blank" rel="noreferrer">{text.map}</a>}
        {batch?.status === 'PLANNED' && stops.length > 1 && <>
          <button type="button" disabled={inactive || index === 0} onClick={() => move(index, -1)}>{text.earlier}</button>
          <button type="button" disabled={inactive || index === stops.length - 1} onClick={() => move(index, 1)}>{text.later}</button>
        </>}
        {batch?.status === 'STARTED' && stop.status === 'PENDING' && <button type="button" disabled={inactive} onClick={() => void update(path, { status: 'OUT_FOR_DELIVERY' })}>{text.dispatch}</button>}
        {stop.status === 'OUT_FOR_DELIVERY' && <>
          <button type="button" disabled={inactive} onClick={() => void update(path, { status: 'DELIVERED' })}>{t('delivered')}</button>
          <button type="button" disabled={inactive} onClick={() => {
            const reason = window.prompt(text.failureReason)?.trim()
            if (reason) void update(path, { status: 'DELIVERY_FAILED', note: reason.slice(0, 255) })
          }}>{text.failed}</button>
        </>}
      </article>
    })}</div>
  </>
}

type Settings = {
  store_name?: string; shop_phone?: string; shop_village?: string; serviceable_villages?: string[]; serviceable_pin_codes?: string[]
  opening_time?: string; closing_time?: string; order_cutoff_time?: string; delivery_start_time?: string; delivery_end_time?: string
  delivery_fee_paise?: number | null; minimum_order_paise?: number | null; free_delivery_threshold_paise?: number | null
  operational_days?: number[]; holidays?: string[]; max_daily_orders?: number; online_orders_enabled: boolean
}

function ShopSettings({ request }: { request: Request }) {
  const { t, text, isHindi } = useOwnerCopy()
  const settings = useResource<Settings>(request, '/admin/settings')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [saved, setSaved] = useState(false)
  const value = settings.data
  const save = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setError('')
    setSaved(false)
    setPending(true)
    try {
      const split = (field: string) => getText(form, field).split(',').map(entry => entry.trim()).filter(Boolean)
      const payload = {
        store_name: getText(form, 'store_name'), shop_phone: getText(form, 'shop_phone') || null, shop_village: getText(form, 'shop_village') || null,
        serviceable_villages: split('villages'), serviceable_pin_codes: split('pins'),
        opening_time: getText(form, 'opening_time'), closing_time: getText(form, 'closing_time'), order_cutoff_time: getText(form, 'order_cutoff_time'),
        delivery_start_time: getText(form, 'delivery_start_time'), delivery_end_time: getText(form, 'delivery_end_time'), max_daily_orders: Number(form.get('capacity')),
        delivery_fee_paise: optionalMoney(form, 'fee'), minimum_order_paise: optionalMoney(form, 'minimum'), free_delivery_threshold_paise: optionalMoney(form, 'free'),
        operational_days: form.getAll('operational_days').map(Number), holidays: split('holidays'),
        online_orders_enabled: form.has('online_orders_enabled'),
      }
      await request('/admin/settings', { method: 'PATCH', body: JSON.stringify(payload) })
      setSaved(true)
      settings.reload()
    } catch (err) { setError(err instanceof Error && err.message !== 'invalidMoney' ? err.message : text.invalidMoney) } finally { setPending(false) }
  }
  const times = [ ['opening_time', text.opening], ['closing_time', text.closing], ['order_cutoff_time', text.cutoff], ['delivery_start_time', text.windowStart], ['delivery_end_time', text.windowEnd] ] as const
  const monetary = [ ['fee', text.fee, value?.delivery_fee_paise], ['minimum', text.minimum, value?.minimum_order_paise], ['free', text.free, value?.free_delivery_threshold_paise] ] as const
  const weekdays = isHindi ? ['सोम', 'मंगल', 'बुध', 'गुरु', 'शुक्र', 'शनि', 'रवि'] : ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
  return <>
    <ResourceStatus {...settings} />
    {saved && <p className="notice" role="status">{text.saved}</p>}
    {value && <form className="form-card owner-form" onSubmit={save}>
      <label>{text.shopName}<input name="store_name" defaultValue={value.store_name || t('brand')} minLength={2} maxLength={255} required /></label>
      <label>{text.shopPhone}<input name="shop_phone" type="tel" maxLength={20} defaultValue={value.shop_phone} /></label>
      <label>{text.village}<input name="shop_village" maxLength={255} defaultValue={value.shop_village} /></label>
      <label>{text.areas}<input name="villages" defaultValue={value.serviceable_villages?.join(', ')} /></label>
      <label>{text.pins}<input name="pins" defaultValue={value.serviceable_pin_codes?.join(', ')} /></label>
      {times.map(([key, label]) => <label key={key}>{label}<input name={key} type="time" required defaultValue={value[key] || ''} /></label>)}
      <fieldset className="address-fields"><legend>{text.days}</legend>{weekdays.map((day, index) => <label className="owner-check" key={index}><input name="operational_days" type="checkbox" value={index} defaultChecked={value.operational_days?.includes(index) ?? true} />{day}</label>)}</fieldset>
      <label>{text.holidays}<input name="holidays" defaultValue={value.holidays?.join(', ')} /></label>
      <label>{text.capacity}<input name="capacity" type="number" required min={1} max={10000} defaultValue={value.max_daily_orders || 20} /></label>
      {monetary.map(([key, label, amount]) => <label key={key}>{label}<input name={key} inputMode="decimal" defaultValue={amount == null ? '' : (amount / 100).toFixed(2)} /></label>)}
      <label className="owner-check"><input type="checkbox" name="online_orders_enabled" defaultChecked={value.online_orders_enabled} />{text.enabled}</label>
      {error && <p className="error-message" role="alert">{error}</p>}
      <button className="primary-button" type="submit" disabled={pending || settings.loading}>{pending ? t('processing') : text.save}</button>
    </form>}
  </>
}

function Dashboard({ request }: { request: Request }) {
  const { text } = useOwnerCopy()
  const orders = useResource<Order[]>(request, '/admin/orders')
  const products = useResource<Product[]>(request, '/admin/products')
  return <>
    <ResourceStatus {...orders} /><ResourceStatus {...products} />
    <dl className="stat-grid">
      <div><dt>{text.totalOrders}</dt><dd>{orders.data?.length ?? '—'}</dd></div>
      <div><dt>{text.lowStock}</dt><dd>{products.data?.filter(product => product.available <= product.low_stock_threshold).length ?? '—'}</dd></div>
    </dl>
    {orders.data && <OrderTotals orders={orders.data} />}
  </>
}

function Reconciliation({ request }: { request: Request }) {
  const { text } = useOwnerCopy()
  const [date, setDate] = useState(todayInIndia)
  const report = useResource<{ methods: Record<string, { received_paise: number; refunded_paise: number }> }>(request, '/admin/reconciliation?day=' + encodeURIComponent(date))
  return <>
    <div className="owner-actions"><label>{text.accountingDate}<input type="date" value={date} onChange={event => { if (event.target.value) setDate(event.target.value) }} /></label></div>
    <ResourceStatus {...report} />
    <div className="stat-grid">{Object.entries(report.data?.methods || {}).map(([method, amounts]) => (
      <div key={method}>
        <strong>{method === 'cash' || method === 'upi' ? text[method] : method}</strong>
        <span>{text.received} {rupees(amounts.received_paise)}</span>
        <span>{text.refunded} {rupees(amounts.refunded_paise)}</span>
        <span>{text.paidNet} {rupees(amounts.received_paise - amounts.refunded_paise)}</span>
      </div>
    ))}</div>
  </>
}

const tabs = ['dashboard', 'catalogue', 'categories', 'orders', 'inventory', 'delivery', 'reconciliation', 'settings'] as const

export function OwnerPortal({ request, operationKey }: { request: Request; operationKey: () => string }) {
  const { t, text } = useOwnerCopy()
  const part = useParams()['*'] || 'dashboard'
  const tab = tabs.find(key => key === part)
  return <main>
    <div className="admin-shell">
      <nav className="admin-sidebar" aria-label={t('shopkeeperTitle')}>
        {tabs.map(key => <NavLink key={key} to={key === 'dashboard' ? '/shopkeeper' : '/shopkeeper/' + key} end>{text[key]}</NavLink>)}
      </nav>
      <section className="admin-content">
        <h1>{tab ? text[tab] : t('notFound')}</h1>
        {tab === 'dashboard' && <Dashboard request={request} />}
        {(tab === 'catalogue' || tab === 'inventory') && <Products key={tab} request={request} operationKey={operationKey} inventory={tab === 'inventory'} />}
        {tab === 'categories' && <Categories request={request} />}
        {tab === 'orders' && <Orders request={request} operationKey={operationKey} />}
        {tab === 'delivery' && <DeliveryPage request={request} />}
        {tab === 'reconciliation' && <Reconciliation request={request} />}
        {tab === 'settings' && <ShopSettings request={request} />}
        {!tab && <Link className="primary-button" to="/shopkeeper">{text.dashboard}</Link>}
      </section>
    </div>
  </main>
}
