import { useEffect, useState, type FormEvent } from 'react'
import { Link, NavLink, useParams } from 'react-router-dom'
import { useTranslation } from 'react-i18next'

type Request = (path: string, options?: RequestInit) => Promise<unknown>
type Staff = { id: number; name: string | null; email: string | null; role: 'admin' | 'shopkeeper'; is_active: boolean }
type AccessEvent = { id: number; actor: string | null; subject: string | null; event: string; created_at: string }
type Refund = {
  id: number; order_number: string; amount_paise: number; method: string
  status: 'PENDING' | 'CONFIRMED' | 'CANCELLED'; reason: string | null; reference: string | null
  actor: string; processed_by: string | null; created_at: string; processed_at: string | null
}
type CollectionTotal = { method: string; received_paise: number; refunded_paise: number }

const labels = {
  en: {
    staff: 'Staff management', audit: 'Access history', refunds: 'Refund review',
    collections: 'Today’s collections', received: 'Received', refunded: 'Refunded', net: 'Net collection',
    email: 'Verified Google account email', grant: 'Grant shopkeeper access', revoke: 'Remove shopkeeper access',
    confirm: 'Remove shopkeeper access for', added: 'Shopkeeper access granted. The account can sign in again to enter store management.',
    removed: 'Shopkeeper access removed and sessions ended.', admin: 'Admin', shopkeeper: 'Shopkeeper',
    active: 'Active', inactive: 'Inactive', noStaff: 'No staff accounts found.', noAudit: 'No access changes recorded.', noRefunds: 'No refunds recorded.',
    actor: 'Changed by', subject: 'Account', system: 'Maintenance command', processedBy: 'Processed by', reference: 'Reference', reason: 'Reason',
    pending: 'Pending payout', confirmed: 'Paid', cancelled: 'Cancelled', cash: 'Cash', upi: 'UPI',
    bootstrapped: 'First administrator assigned', granted: 'Shopkeeper access granted', revoked: 'Shopkeeper access removed',
    migrated: 'Existing shop operator moved to Shopkeeper', loadFailed: 'Could not load these records.',
    signInFirst: 'Ask the shopkeeper to sign in with Google first.', separateAccount: 'Use a separate account for shopkeeper access.',
    staffMissing: 'This account no longer has shopkeeper access.', invalidEmail: 'Enter a valid email address.', updateFailed: 'Could not update shopkeeper access.',
  },
  hi: {
    staff: 'स्टाफ़ प्रबंधन', audit: 'पहुँच का इतिहास', refunds: 'रिफंड की समीक्षा',
    collections: 'आज की प्राप्ति', received: 'प्राप्त राशि', refunded: 'लौटाई गई राशि', net: 'शुद्ध प्राप्ति',
    email: 'सत्यापित Google खाते का ईमेल', grant: 'दुकानदार की पहुँच दें', revoke: 'दुकानदार की पहुँच हटाएँ',
    confirm: 'इस खाते की दुकानदार पहुँच हटाएँ', added: 'दुकानदार की पहुँच दी गई। दुकान प्रबंधन खोलने के लिए खाते से दोबारा साइन इन करें।',
    removed: 'दुकानदार की पहुँच हटा दी गई और सत्र समाप्त कर दिए गए।', admin: 'व्यवस्थापक', shopkeeper: 'दुकानदार',
    active: 'सक्रिय', inactive: 'निष्क्रिय', noStaff: 'कोई स्टाफ़ खाता नहीं मिला।', noAudit: 'पहुँच में कोई बदलाव दर्ज नहीं है।', noRefunds: 'कोई रिफंड दर्ज नहीं है।',
    actor: 'बदलाव करने वाला', subject: 'खाता', system: 'रखरखाव कमांड', processedBy: 'दर्ज करने वाला', reference: 'संदर्भ', reason: 'कारण',
    pending: 'राशि लौटाना बाकी', confirmed: 'राशि लौटा दी गई', cancelled: 'रद्द', cash: 'नकद', upi: 'यूपीआई',
    bootstrapped: 'पहला व्यवस्थापक नियुक्त किया गया', granted: 'दुकानदार की पहुँच दी गई', revoked: 'दुकानदार की पहुँच हटाई गई',
    migrated: 'मौजूदा दुकान संचालक को दुकानदार की भूमिका दी गई', loadFailed: 'ये रिकॉर्ड लोड नहीं हो सके।',
    signInFirst: 'दुकानदार से पहले Google से साइन इन करने को कहें।', separateAccount: 'दुकानदार की पहुँच के लिए अलग खाते का इस्तेमाल करें।',
    staffMissing: 'इस खाते में अब दुकानदार की पहुँच नहीं है।', invalidEmail: 'सही ईमेल पता दर्ज करें।', updateFailed: 'दुकानदार की पहुँच बदली नहीं जा सकी।',
  },
}

function useAdminCopy() {
  const { t, i18n } = useTranslation()
  const language = i18n.language === 'hi' ? 'hi' : 'en'
  return { t, text: labels[language], locale: language === 'hi' ? 'hi-IN' : 'en-IN' }
}

function displayDate(value: string, locale: string) {
  const utc = /(?:Z|[+-]\d{2}:\d{2})$/.test(value) ? value : `${value}Z`
  const date = new Date(utc)
  return Number.isNaN(date.getTime()) ? value : new Intl.DateTimeFormat(locale, {
    dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Kolkata',
  }).format(date)
}

function useAdminList<T>(request: Request, path: string) {
  const [version, setVersion] = useState(0)
  const [result, setResult] = useState<{ path: string; version: number; rows?: T[]; error?: string }>()
  useEffect(() => {
    const controller = new AbortController()
    request(path, { signal: controller.signal, cache: 'no-store' })
      .then(response => { if (!controller.signal.aborted) setResult({ path, version, rows: response as T[] }) })
      .catch(error => { if (!controller.signal.aborted) setResult({ path, version, error: (error as Error).message }) })
    return () => controller.abort()
  }, [request, path, version])
  const current = result?.path === path && result.version === version ? result : undefined
  return { rows: current?.rows, error: current?.error, loading: !current, reload: () => setVersion(value => value + 1) }
}

function ListStatus({ loading, error, reload }: { loading: boolean; error?: string; reload: () => void }) {
  const { t, text } = useAdminCopy()
  if (loading) return <p role="status">{t('loading')}</p>
  if (!error) return null
  return <div className="error-message"><p role="alert">{text.loadFailed}</p><button className="icon-button" type="button" onClick={reload}>{t('retry')}</button></div>
}

function StaffManagement({ request }: { request: Request }) {
  const { t, text } = useAdminCopy()
  const staff = useAdminList<Staff>(request, '/admin/staff')
  const [email, setEmail] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<'' | 'signInFirst' | 'separateAccount' | 'staffMissing' | 'invalidEmail' | 'updateFailed'>('')
  const [success, setSuccess] = useState<'' | 'added' | 'removed'>('')

  async function changeAccess(path: string, options: RequestInit, message: 'added' | 'removed') {
    setPending(true)
    setError('')
    setSuccess('')
    try {
      await request(path, options)
      setSuccess(message)
      staff.reload()
      return true
    } catch (failure) {
      const status = failure instanceof Error && 'status' in failure ? failure.status : undefined
      if (status === 404) setError(message === 'added' ? 'signInFirst' : 'staffMissing')
      else if (message === 'added' && status === 409) setError('separateAccount')
      else if (message === 'added' && status === 422) setError('invalidEmail')
      else setError('updateFailed')
      if (message === 'removed' && status === 404) staff.reload()
      return false
    } finally {
      setPending(false)
    }
  }

  async function grant(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending || !email.trim()) return
    const granted = await changeAccess('/admin/staff/shopkeepers', { method: 'POST', body: JSON.stringify({ email: email.trim() }) }, 'added')
    if (granted) setEmail('')
  }

  function revoke(account: Staff) {
    const accountLabel = account.email || account.name || String(account.id)
    if (!pending && window.confirm(`${text.confirm} ${accountLabel}?`)) {
      void changeAccess(`/admin/staff/shopkeepers/${account.id}`, { method: 'DELETE' }, 'removed')
    }
  }

  return <>
    <form className="form-card access-form" onSubmit={grant}>
      <label>{text.email}<input type="email" maxLength={254} value={email} onChange={event => setEmail(event.target.value)} required disabled={pending} /></label>
      <button className="primary-button" disabled={pending}>{text.grant}</button>
    </form>
    {success && <p className="notice" role="status">{text[success]}</p>}
    {error && <p className="error-message" role="alert">{text[error]}</p>}
    <ListStatus {...staff} />
    {staff.rows?.length === 0 && <p>{text.noStaff}</p>}
    {Boolean(staff.rows?.length) && <ul className="admin-list access-list">{staff.rows?.map(account => (
      <li className="admin-row" key={account.id}>
        <div><strong>{account.name || account.email || account.id}</strong>
          {account.email && account.name && <p>{account.email}</p>}
          <p>{text[account.role]} · {account.is_active ? text.active : text.inactive}</p>
        </div>
        {account.role === 'shopkeeper' && <button className="icon-button" type="button" disabled={pending} onClick={() => revoke(account)} aria-label={`${text.revoke} · ${account.email || account.name || account.id}`}>
          {text.revoke}
        </button>}
      </li>
    ))}</ul>}
    {pending && <p role="status">{t('processing')}</p>}
  </>
}

function AccessHistory({ request }: { request: Request }) {
  const { text, locale } = useAdminCopy()
  const audit = useAdminList<AccessEvent>(request, '/admin/audit')
  const events: Record<string, string> = {
    ADMIN_BOOTSTRAPPED: text.bootstrapped, SHOPKEEPER_GRANTED: text.granted,
    SHOPKEEPER_REVOKED: text.revoked, SHOPKEEPER_MIGRATED: text.migrated,
  }
  return <>
    <ListStatus {...audit} />
    {audit.rows?.length === 0 && <p>{text.noAudit}</p>}
    {Boolean(audit.rows?.length) && <ul className="admin-list access-list">{audit.rows?.map(entry => (
      <li className="admin-row" key={entry.id}>
        <div><strong>{events[entry.event] || entry.event}</strong>
          <p>{text.subject} · {entry.subject || '—'}</p>
          <p>{text.actor} · {entry.actor || text.system}</p>
        </div>
        <time dateTime={entry.created_at}>{displayDate(entry.created_at, locale)}</time>
      </li>
    ))}</ul>}
  </>
}

function RefundReview({ request }: { request: Request }) {
  const { t, text, locale } = useAdminCopy()
  const [page, setPage] = useState(0)
  const pageSize = 20
  const refunds = useAdminList<Refund>(request, `/admin/refunds?limit=${pageSize + 1}&offset=${page * pageSize}`)
  const statuses = { PENDING: text.pending, CONFIRMED: text.confirmed, CANCELLED: text.cancelled }
  const methods: Record<string, string> = { cash: text.cash, upi: text.upi }
  return <>
    <ListStatus {...refunds} />
    {refunds.rows?.length === 0 && <p>{text.noRefunds}</p>}
    {Boolean(refunds.rows?.length) && <ul className="admin-list access-list">{refunds.rows?.slice(0, pageSize).map(refund => (
      <li className="admin-row" key={refund.id}>
        <div><strong>{refund.order_number} · ₹{(refund.amount_paise / 100).toFixed(2)}</strong>
          <p>{statuses[refund.status]} · {methods[refund.method] || refund.method}</p>
          {refund.reason && <p>{text.reason} · {refund.reason}</p>}
          {refund.reference && <p>{text.reference} · {refund.reference}</p>}
          <p>{text.actor} · {refund.actor}</p>
          {refund.processed_by && <p>{text.processedBy} · {refund.processed_by}</p>}
        </div>
        <time dateTime={refund.processed_at || refund.created_at}>{displayDate(refund.processed_at || refund.created_at, locale)}</time>
      </li>
    ))}</ul>}
    {(page > 0 || (refunds.rows?.length || 0) > pageSize) && <div className="owner-actions">
      <button type="button" className="icon-button" disabled={page === 0 || refunds.loading} onClick={() => setPage(value => value - 1)}>{t('previous')}</button>
      <button type="button" className="icon-button" disabled={!refunds.rows || refunds.rows.length <= pageSize} onClick={() => setPage(value => value + 1)}>{t('more')}</button>
    </div>}
  </>
}

function CollectionSummary({ request }: { request: Request }) {
  const { text, locale } = useAdminCopy()
  const totals = useAdminList<CollectionTotal>(request, '/admin/daily-collections')
  const money = new Intl.NumberFormat(locale, { style: 'currency', currency: 'INR' })
  return <>
    <ListStatus {...totals} />
    {totals.rows && <ul className="admin-list access-list">{totals.rows.map(total => (
      <li className="admin-row" key={total.method}>
        <div>
          <strong>{total.method === 'cash' || total.method === 'upi' ? text[total.method] : total.method}</strong>
          <p>{text.received} · {money.format(total.received_paise / 100)}</p>
          <p>{text.refunded} · {money.format(total.refunded_paise / 100)}</p>
          <p>{text.net} · {money.format((total.received_paise - total.refunded_paise) / 100)}</p>
        </div>
      </li>
    ))}</ul>}
  </>
}

const sections = ['staff', 'audit', 'refunds', 'collections'] as const

export function AdminPortal({ request }: { request: Request }) {
  const { t, text } = useAdminCopy()
  const path = useParams()['*'] || 'staff'
  const section = sections.find(item => item === path)
  return <main>
    <div className="admin-shell">
      <nav className="admin-sidebar" aria-label={t('adminTitle')}>
        {sections.map(item => <NavLink key={item} to={item === 'staff' ? '/admin' : `/admin/${item}`} end>{text[item]}</NavLink>)}
      </nav>
      <section className="admin-content">
        <h1>{section ? text[section] : t('notFound')}</h1>
        {section === 'staff' && <StaffManagement request={request} />}
        {section === 'audit' && <AccessHistory request={request} />}
        {section === 'refunds' && <RefundReview request={request} />}
        {section === 'collections' && <CollectionSummary request={request} />}
        {!section && <Link className="primary-button" to="/admin">{text.staff}</Link>}
      </section>
    </div>
  </main>
}
