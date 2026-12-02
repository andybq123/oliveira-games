import { useEffect, useState } from 'react'
import { authHeaders, brl, fetchCategories, lookupImei, type Category, type Product } from '../api'

const STATUSES = ['recebido', 'em_analise', 'aguardando_peca', 'em_reparo', 'pronto', 'entregue', 'cancelado']
const STATUS_LABELS: Record<string, string> = {
  recebido: 'Recebido', em_analise: 'Em análise', aguardando_peca: 'Aguardando peça',
  em_reparo: 'Em reparo', pronto: 'Pronto para retirada', entregue: 'Entregue', cancelado: 'Cancelado',
}
const SALE_STATUSES = ['pendente', 'pago', 'cancelado', 'entregue']
const PAYMENTS = ['dinheiro', 'pix', 'cartao', 'mercado_pago']

interface OSRow {
  id: number; protocol: string; device_type: string; brand: string; model: string;
  problem: string; status: string; status_label: string; diagnosis: string; notes: string;
  price_estimate: number | null; price_final: number | null;
  customer: { name: string; phone: string; email?: string };
  photos: string[]; created_by: string; serial_imei: string;
  history: { from_status: string; to_status: string; status_label: string; note: string; created_at: string | null }[];
}
interface SaleRow {
  kind: 'sale' | 'order'; id: number; channel: string;
  items: { product_id: number; name: string; qty: number; unit_price: number }[];
  total: number; payment_method: string; status: string;
  customer_name: string; customer_phone: string; created_at: string | null;
}
interface Stats {
  products: number; customers: number; os_total: number; os_pronto: number; os_abertas: number;
  os_by_status: Record<string, number>; sales_today: number; sales_month: number;
  low_stock: { id: number; name: string; stock: number; status: string }[];
}

type Tab = 'resumo' | 'vendas' | 'os' | 'produtos' | 'categorias' | 'conta'

export default function Admin() {
  const [token, setToken] = useState(localStorage.getItem('og_token') || '')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [ok, setOk] = useState('')
  const [tab, setTab] = useState<Tab>('resumo')
  const [osList, setOsList] = useState<OSRow[]>([])
  const [products, setProducts] = useState<Product[]>([])
  const [categories, setCategories] = useState<Category[]>([])
  const [sales, setSales] = useState<SaleRow[]>([])
  const [stats, setStats] = useState<Stats | null>(null)
  const [osSearch, setOsSearch] = useState('')
  const [osStatus, setOsStatus] = useState('')
  const [osDetail, setOsDetail] = useState<OSRow | null>(null)
  // novo produto / edição
  const [pf, setPf] = useState({ id: 0, name: '', category: 'games', subcategory: 'consoles', price: '', stock: '1', status: 'in_stock', description: '', image_url: '', warranty_months: '' })
  const [photoFile, setPhotoFile] = useState<File | null>(null)
  // nova venda (balcão)
  const [saleItems, setSaleItems] = useState<{ product_id: number; qty: number }[]>([])
  const [saleProduct, setSaleProduct] = useState('')
  const [saleQty, setSaleQty] = useState(1)
  const [salePayment, setSalePayment] = useState('dinheiro')
  const [saleCustomer, setSaleCustomer] = useState('')
  // nova categoria
  const [cf, setCf] = useState({ name: '', parent_id: '' })
  // nova OS (aberta só pela loja — o cliente não abre OS pelo site)
  const [osf, setOsf] = useState({ customer_name: '', customer_phone: '', device_type: 'celular', brand: '', model: '', serial_imei: '', problem: '', price_estimate: '' })
  const [imeiMsg, setImeiMsg] = useState('')
  const [imeiOk, setImeiOk] = useState('')
  // pedidos de orçamento + base TAC
  const [budgets, setBudgets] = useState<{ id: number; name: string; phone: string; device_type: string; brand: string; model: string; problem: string; status: string; created_at: string | null }[]>([])
  const [tac, setTac] = useState<{ total: number; by_source: Record<string, number>; fourzerotwo_configured: boolean } | null>(null)
  // troca de senha
  const [pw, setPw] = useState({ current: '', next: '' })

  const load = async () => {
    const h = authHeaders()
    const [s, o, p, c, v, b, t] = await Promise.all([
      fetch('/api/admin/stats', { headers: h }),
      fetch('/api/admin/os', { headers: h }),
      fetch('/api/admin/products', { headers: h }),
      fetch('/api/admin/categories', { headers: h }),
      fetch('/api/admin/sales', { headers: h }),
      fetch('/api/admin/budget-requests', { headers: h }),
      fetch('/api/admin/tac/status', { headers: h }),
    ])
    if (s.ok) setStats(await s.json())
    if (o.ok) setOsList(await o.json())
    if (p.ok) setProducts(await p.json())
    if (c.ok) setCategories(await c.json())
    if (v.ok) setSales(await v.json())
    if (b.ok) setBudgets(await b.json())
    if (t.ok) setTac(await t.json())
  }
  useEffect(() => { if (token) { load(); fetchCategories().then(setCategories) } }, [token]) // eslint-disable-line

  const login = async (e: React.FormEvent) => {
    e.preventDefault(); setError('')
    const r = await fetch('/api/admin/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, password }) })
    if (!r.ok) { setError('E-mail ou senha inválidos.'); return }
    const d = await r.json()
    localStorage.setItem('og_token', d.token)
    setToken(d.token)
  }

  const api = async (url: string, method: string, body?: unknown) => {
    const r = await fetch(url, { method, headers: authHeaders(), body: body === undefined ? undefined : JSON.stringify(body) })
    return r
  }

  const updateOsStatus = async (id: number, status: string) => {
    const r = await api(`/api/admin/os/${id}`, 'PATCH', { status })
    if (r.ok) { setOk('Status da OS atualizado.'); load() } else setError('Falha ao atualizar a OS.')
  }

  const openOs = async (id: number) => {
    const r = await fetch(`/api/admin/os/${id}`, { headers: authHeaders() })
    if (r.ok) setOsDetail(await r.json())
  }

  const saveOsDetail = async () => {
    if (!osDetail) return
    const r = await api(`/api/admin/os/${osDetail.id}`, 'PATCH', {
      status: osDetail.status, diagnosis: osDetail.diagnosis,
      price_final: osDetail.price_final, notes: osDetail.notes,
    })
    if (r.ok) { setOk('OS atualizada.'); setOsDetail(null); load() } else setError('Falha ao salvar a OS.')
  }

  const saveProduct = async (e: React.FormEvent) => {
    e.preventDefault(); setError('')
    const body = {
      name: pf.name, category: pf.category, subcategory: pf.subcategory,
      price: pf.price ? parseFloat(pf.price) : null, stock: parseInt(pf.stock || '1', 10),
      status: pf.status, description: pf.description, image_url: pf.image_url,
      warranty_months: pf.warranty_months ? parseInt(pf.warranty_months, 10) : null,
    }
    const r = pf.id
      ? await api(`/api/admin/products/${pf.id}`, 'PUT', body)
      : await api('/api/admin/products', 'POST', body)
    if (!r.ok) { setError('Falha ao salvar o produto (nome duplicado?).'); return }
    const saved = await r.json()
    if (photoFile) {
      const fd = new FormData()
      fd.append('photo', photoFile)
      const pr = await fetch(`/api/admin/products/${saved.id}/photo`, {
        method: 'POST', headers: { Authorization: `Bearer ${localStorage.getItem('og_token')}` }, body: fd,
      })
      if (!pr.ok) setError('Produto salvo, mas a foto não foi enviada (use JPG/PNG/WebP até 5 MB).')
    }
    setPf({ id: 0, name: '', category: 'games', subcategory: 'consoles', price: '', stock: '1', status: 'in_stock', description: '', image_url: '', warranty_months: '' })
    setPhotoFile(null)
    setOk('Produto salvo.')
    load()
  }

  const deleteProduct = async (id: number) => {
    if (!confirm('Excluir este produto?')) return
    const r = await api(`/api/admin/products/${id}`, 'DELETE')
    if (r.ok) load(); else setError('Falha ao excluir o produto.')
  }

  const saleTotal = saleItems.reduce((t, it) => {
    const p = products.find(x => x.id === it.product_id)
    return t + (p?.price || 0) * it.qty
  }, 0)

  const createSale = async (e: React.FormEvent) => {
    e.preventDefault(); setError('')
    if (!saleItems.length) { setError('Adicione ao menos um produto à venda.'); return }
    const r = await api('/api/admin/sales', 'POST', {
      channel: 'fisica', items: saleItems, payment_method: salePayment,
      status: 'pago', customer_name: saleCustomer,
    })
    if (!r.ok) { setError('Falha ao registrar a venda (produto sem preço?).'); return }
    setSaleItems([]); setSaleCustomer(''); setOk('Venda registrada no balcão.')
    load()
  }

  const setSaleStatus = async (row: SaleRow, status: string) => {
    const url = row.kind === 'sale' ? `/api/admin/sales/${row.id}` : `/api/admin/orders/${row.id}`
    const r = await api(url, 'PATCH', { status })
    if (r.ok) { setOk('Venda atualizada.'); load() } else setError('Falha ao atualizar a venda.')
  }

  const createCategory = async (e: React.FormEvent) => {
    e.preventDefault(); setError('')
    const r = await api('/api/admin/categories', 'POST', {
      name: cf.name, parent_id: cf.parent_id ? parseInt(cf.parent_id, 10) : null,
    })
    if (!r.ok) { setError('Falha ao criar categoria (nome/slug duplicado?).'); return }
    setCf({ name: '', parent_id: '' }); setOk('Categoria criada.'); load()
  }

  const changePassword = async (e: React.FormEvent) => {
    e.preventDefault(); setError('')
    const r = await api('/api/admin/change-password', 'POST', { current_password: pw.current, new_password: pw.next })
    if (!r.ok) { setError('Senha atual incorreta ou nova senha com menos de 8 caracteres.'); return }
    setPw({ current: '', next: '' }); setOk('Senha alterada. Use a nova senha no próximo login.')
  }

  /** Consulta o IMEI na base TAC local (Osmocom -> MoazEb) e preenche marca/modelo. */
  const lookupImeiForOs = async () => {
    setImeiMsg(''); setImeiOk('')
    const imei = osf.serial_imei.trim()
    if (!imei) { setImeiMsg('Digite o IMEI (15 dígitos) para consultar.'); return }
    try {
      const d = await lookupImei(imei)
      setOsf(f => ({ ...f, brand: d.brand, model: d.model }))
      setImeiOk(`Aparelho identificado: ${d.brand} ${d.model} (fonte: ${d.source === 'osmocom' ? 'Osmocom' : d.source === 'moazeb' ? 'MoazEb' : 'FourZeroTwo'}). Confira os dados antes de salvar.`)
    } catch (err) {
      const e = err as Error & { manualFill?: boolean }
      setImeiMsg(e.manualFill ? 'Aparelho não encontrado pelo IMEI — preencha marca e modelo manualmente.' : e.message)
    }
  }

  const createOs = async (e: React.FormEvent) => {
    e.preventDefault(); setError(''); setImeiMsg('')
    const r = await api('/api/admin/os', 'POST', {
      customer_name: osf.customer_name, customer_phone: osf.customer_phone,
      device_type: osf.device_type, brand: osf.brand, model: osf.model,
      serial_imei: osf.serial_imei, problem: osf.problem,
      price_estimate: osf.price_estimate ? parseFloat(osf.price_estimate) : null,
    })
    if (!r.ok) { setError('Falha ao abrir a OS. Confira nome, telefone e problema.'); return }
    const d = await r.json()
    setOsf({ customer_name: '', customer_phone: '', device_type: 'celular', brand: '', model: '', serial_imei: '', problem: '', price_estimate: '' })
    setOk(`OS ${d.protocol} aberta. Protocolo enviado ao cliente no WhatsApp.`)
    load()
  }

  const setBudgetStatus = async (id: number, status: string) => {
    const r = await api(`/api/admin/budget-requests/${id}`, 'PATCH', { status })
    if (r.ok) { setOk('Pedido de orçamento atualizado.'); load() } else setError('Falha ao atualizar o pedido.')
  }

  const importTac = async () => {
    const r = await api('/api/admin/tac/import', 'POST')
    if (r.ok) setOk('Importação da base TAC completa iniciada em segundo plano (~290 mil TACs). Acompanhe em alguns minutos.')
    else setError('Falha ao iniciar a importação da base TAC.')
  }

  const filteredOs = osList.filter(o =>
    (!osStatus || o.status === osStatus) &&
    (!osSearch || `${o.protocol} ${o.customer.name} ${o.customer.phone} ${o.brand} ${o.model}`.toLowerCase().includes(osSearch.toLowerCase())))

  const subcats = categories.find(c => c.slug === pf.category)?.children || []

  if (!token) {
    return (
      <section className="container">
        <h1>Área da loja</h1>
        <p style={{ color: 'var(--muted)' }}>Acesso restrito à equipe da Oliveira Games. Use o e-mail e a senha definidos em ADMIN_EMAIL / ADMIN_PASSWORD no primeiro acesso.</p>
        <form onSubmit={login}>
          <label>E-mail</label><input value={email} onChange={e => setEmail(e.target.value)} type="email" />
          <label>Senha</label><input value={password} onChange={e => setPassword(e.target.value)} type="password" />
          <button className="btn" style={{ marginTop: 16 }}>Entrar</button>
        </form>
        {error && <p className="error">{error}</p>}
      </section>
    )
  }

  return (
    <section className="container">
      <h1>Área da loja</h1>
      {ok && <p className="ok-msg">{ok}</p>}
      {error && <p className="error">{error}</p>}
      <div className="filters">
        {(['resumo', 'vendas', 'os', 'produtos', 'categorias', 'conta'] as Tab[]).map(t => (
          <button key={t} className={tab === t ? 'active' : ''} onClick={() => { setTab(t); setOk(''); setError('') }}>
            {{ resumo: 'Resumo', vendas: 'Vendas', os: 'Assistência', produtos: 'Produtos', categorias: 'Categorias', conta: 'Conta' }[t]}
          </button>
        ))}
        <button onClick={() => { localStorage.removeItem('og_token'); setToken('') }}>Sair</button>
      </div>

      {tab === 'resumo' && stats && (
        <>
          <div className="admin-grid">
            <div className="stat"><b>{brl(stats.sales_today)}</b>Vendas hoje</div>
            <div className="stat"><b>{brl(stats.sales_month)}</b>Vendas no mês</div>
            <div className="stat"><b>{stats.os_abertas}</b>OS abertas</div>
            <div className="stat"><b>{stats.os_pronto}</b>Prontas p/ retirada</div>
            <div className="stat"><b>{stats.products}</b>Produtos</div>
            <div className="stat"><b>{stats.customers}</b>Clientes</div>
          </div>
          <h2>OS por status</h2>
          <p>{Object.entries(stats.os_by_status).map(([s, n]) => `${STATUS_LABELS[s] || s}: ${n}`).join(' · ') || 'Nenhuma OS.'}</p>
          <h2>Estoque baixo</h2>
          {stats.low_stock.length === 0 ? <p>Nenhum produto com estoque baixo.</p> : (
            <ul>{stats.low_stock.map(p => <li key={p.id}>{p.name} — estoque {p.stock} ({p.status})</li>)}</ul>
          )}
        </>
      )}

      {tab === 'vendas' && (
        <>
          <h2>Registrar venda no balcão</h2>
          <form onSubmit={createSale} style={{ maxWidth: 'none' }}>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <select value={saleProduct} onChange={e => setSaleProduct(e.target.value)} style={{ flex: 2, minWidth: 200 }}>
                <option value="">Escolha o produto…</option>
                {products.filter(p => p.price).map(p => <option key={p.id} value={p.id}>{p.name} — {brl(p.price)}</option>)}
              </select>
              <input type="number" min={1} value={saleQty} onChange={e => setSaleQty(parseInt(e.target.value || '1', 10))} style={{ width: 90 }} aria-label="Quantidade" />
              <button type="button" className="btn ghost" onClick={() => {
                if (!saleProduct) return
                setSaleItems([...saleItems, { product_id: parseInt(saleProduct, 10), qty: saleQty }])
              }}>Adicionar item</button>
            </div>
            {saleItems.length > 0 && (
              <ul>{saleItems.map((it, i) => {
                const p = products.find(x => x.id === it.product_id)
                return <li key={i}>{p?.name} — {it.qty}x {brl(p?.price)} <button type="button" onClick={() => setSaleItems(saleItems.filter((_, j) => j !== i))}>remover</button></li>
              })}</ul>
            )}
            <label>Pagamento</label>
            <select value={salePayment} onChange={e => setSalePayment(e.target.value)}>
              {PAYMENTS.map(p => <option key={p} value={p}>{p}</option>)}
            </select>
            <label>Cliente (opcional)</label>
            <input value={saleCustomer} onChange={e => setSaleCustomer(e.target.value)} placeholder="Nome do cliente" />
            <p>Total: <strong>{brl(saleTotal)}</strong></p>
            <button className="btn">Registrar venda</button>
          </form>
          <h2 style={{ marginTop: 24 }}>Vendas — balcão e online</h2>
          <table>
            <thead><tr><th>Data</th><th>Canal</th><th>Itens</th><th>Total</th><th>Pagamento</th><th>Status</th></tr></thead>
            <tbody>
              {sales.map(s => (
                <tr key={`${s.kind}-${s.id}`}>
                  <td>{s.created_at?.slice(0, 10)}</td>
                  <td>{s.channel === 'fisica' ? '🏪 Balcão' : '🌐 Online'}</td>
                  <td>{s.items.map(i => `${i.qty}x ${i.name}`).join('; ')}</td>
                  <td>{brl(s.total)}</td>
                  <td>{s.payment_method}</td>
                  <td>
                    <select value={s.status} onChange={e => setSaleStatus(s, e.target.value)}>
                      {(s.kind === 'sale' ? SALE_STATUSES : ['pendente', 'pago', 'reservado', 'cancelado']).map(st => <option key={st} value={st}>{st}</option>)}
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {sales.length === 0 && <p>Nenhuma venda registrada ainda.</p>}
        </>
      )}

      {tab === 'os' && (
        <>
          <h2>Nova OS — aberta pela loja</h2>
          <p style={{ color: 'var(--muted)' }}>O cliente não abre OS pelo site. Informe só o IMEI e use <strong>Consultar IMEI</strong> para preencher marca e modelo pela base TAC (Osmocom + MoazEb). Se o aparelho não for encontrado, preencha marca e modelo manualmente.</p>
          <form onSubmit={createOs} style={{ maxWidth: 'none' }}>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
              <div>
                <label>Nome do cliente</label>
                <input value={osf.customer_name} onChange={e => setOsf({ ...osf, customer_name: e.target.value })} placeholder="Ex.: Maria Silva" />
              </div>
              <div>
                <label>Telefone / WhatsApp</label>
                <input value={osf.customer_phone} onChange={e => setOsf({ ...osf, customer_phone: e.target.value })} placeholder="(47) 99999-0000" />
              </div>
              <div>
                <label>IMEI (15 dígitos)</label>
                <div style={{ display: 'flex', gap: 8 }}>
                  <input value={osf.serial_imei} onChange={e => setOsf({ ...osf, serial_imei: e.target.value })} placeholder="Ex.: 356938035643809" />
                  <button className="btn yellow" type="button" onClick={lookupImeiForOs} style={{ whiteSpace: 'nowrap' }}>Consultar IMEI</button>
                </div>
              </div>
              <div>
                <label>Tipo de aparelho</label>
                <select value={osf.device_type} onChange={e => setOsf({ ...osf, device_type: e.target.value })}>
                  <option value="celular">Celular</option>
                  <option value="console">Console / videogame</option>
                  <option value="computador">Computador / notebook</option>
                  <option value="outro">Outro</option>
                </select>
              </div>
              <div>
                <label>Marca</label>
                <input value={osf.brand} onChange={e => setOsf({ ...osf, brand: e.target.value })} placeholder="Preenchida pelo IMEI ou manual" />
              </div>
              <div>
                <label>Modelo</label>
                <input value={osf.model} onChange={e => setOsf({ ...osf, model: e.target.value })} placeholder="Preenchido pelo IMEI ou manual" />
              </div>
            </div>
            <label>Problema informado pelo cliente</label>
            <textarea value={osf.problem} onChange={e => setOsf({ ...osf, problem: e.target.value })} placeholder="Ex.: tela trincada, não liga..." rows={2} />
            <label>Orçamento estimado (R$, opcional)</label>
            <input type="number" step="0.01" value={osf.price_estimate} onChange={e => setOsf({ ...osf, price_estimate: e.target.value })} placeholder="Ex.: 350" />
            {imeiOk && <p className="ok-msg">{imeiOk}</p>}
            {imeiMsg && <p className="error">{imeiMsg}</p>}
            <button className="btn" type="submit" style={{ marginTop: 16 }}>Abrir OS</button>
          </form>

          <h2 style={{ marginTop: 28 }}>Ordens de serviço</h2>
          <div className="filters">
            <input placeholder="Buscar por protocolo, cliente, telefone ou aparelho…" value={osSearch} onChange={e => setOsSearch(e.target.value)} style={{ flex: 2, minWidth: 220 }} />
            <select value={osStatus} onChange={e => setOsStatus(e.target.value)} style={{ width: 200 }}>
              <option value="">Todos os status</option>
              {STATUSES.map(s => <option key={s} value={s}>{STATUS_LABELS[s]}</option>)}
            </select>
          </div>
          <table>
            <thead><tr><th>Protocolo</th><th>Cliente</th><th>Aparelho</th><th>Problema</th><th>Status</th><th></th></tr></thead>
            <tbody>
              {filteredOs.map(o => (
                <tr key={o.id}>
                  <td>{o.protocol}</td>
                  <td>{o.customer.name}<br /><small style={{ color: 'var(--muted)' }}>{o.customer.phone}</small></td>
                  <td>{o.brand} {o.model} ({o.device_type})</td>
                  <td>{o.problem}</td>
                  <td>
                    <select value={o.status} onChange={e => updateOsStatus(o.id, e.target.value)}>
                      {STATUSES.map(s => <option key={s} value={s}>{STATUS_LABELS[s]}</option>)}
                    </select>
                    {o.status === 'pronto' && <div><small>✅ cliente avisado no WhatsApp</small></div>}
                  </td>
                  <td><button className="btn ghost" onClick={() => openOs(o.id)}>Detalhes</button></td>
                </tr>
              ))}
            </tbody>
          </table>
          {filteredOs.length === 0 && <p>Nenhuma OS encontrada.</p>}
          {osDetail && (
            <div className="card" style={{ marginTop: 16 }}>
              <h2>{osDetail.protocol} — {osDetail.brand} {osDetail.model}</h2>
              <p>Cliente: {osDetail.customer.name} — {osDetail.customer.phone}</p>
              <p>Problema: {osDetail.problem}</p>
              <label>Diagnóstico</label>
              <textarea value={osDetail.diagnosis} onChange={e => setOsDetail({ ...osDetail, diagnosis: e.target.value })} />
              <label>Valor final (R$)</label>
              <input type="number" step="0.01" value={osDetail.price_final ?? ''} onChange={e => setOsDetail({ ...osDetail, price_final: e.target.value ? parseFloat(e.target.value) : null })} />
              <label>Observações internas (não aparecem para o cliente)</label>
              <textarea value={osDetail.notes} onChange={e => setOsDetail({ ...osDetail, notes: e.target.value })} />
              <label>Status</label>
              <select value={osDetail.status} onChange={e => setOsDetail({ ...osDetail, status: e.target.value })}>
                {STATUSES.map(s => <option key={s} value={s}>{STATUS_LABELS[s]}</option>)}
              </select>
              <h3>Histórico</h3>
              <ul className="timeline">
                {osDetail.history.map((h, i) => <li key={i} className="done">{h.status_label}{h.note ? ` — ${h.note}` : ''} <small>({h.created_at?.slice(0, 16).replace('T', ' ')})</small></li>)}
              </ul>
              {osDetail.photos.length > 0 && <p>Fotos: {osDetail.photos.map((ph, i) => <a key={i} href={ph} target="_blank" rel="noreferrer">foto {i + 1} </a>)}</p>}
              <div style={{ display: 'flex', gap: 8, marginTop: 12 }}>
                <button className="btn" onClick={saveOsDetail}>Salvar</button>
                <button className="btn yellow" onClick={async () => { const r = await api(`/api/admin/os/${osDetail.id}/ready`, 'POST'); if (r.ok) { setOk('OS marcada como pronta e cliente avisado.'); setOsDetail(null); load() } }}>Marcar pronta</button>
                <button className="btn ghost" onClick={() => setOsDetail(null)}>Fechar</button>
              </div>
            </div>
          )}

          <h2 style={{ marginTop: 28 }}>Pedidos de orçamento do site</h2>
          <p style={{ color: 'var(--muted)' }}>Pedidos feitos pelo site público. Não são OS — quando o cliente trouxer o aparelho, abra a OS acima.</p>
          {budgets.length === 0 ? <p>Nenhum pedido de orçamento.</p> : (
            <table>
              <thead><tr><th>Cliente</th><th>Aparelho</th><th>Problema</th><th>Status</th></tr></thead>
              <tbody>
                {budgets.map(b => (
                  <tr key={b.id}>
                    <td>{b.name}<br /><small style={{ color: 'var(--muted)' }}>{b.phone}</small></td>
                    <td>{b.brand} {b.model} ({b.device_type})</td>
                    <td>{b.problem}</td>
                    <td>
                      <select value={b.status} onChange={e => setBudgetStatus(b.id, e.target.value)}>
                        <option value="novo">Novo</option>
                        <option value="respondido">Respondido</option>
                        <option value="convertido">Convertido em OS</option>
                        <option value="arquivado">Arquivado</option>
                      </select>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          <h2 style={{ marginTop: 28 }}>Base TAC (consulta de IMEI)</h2>
          <div className="card">
            <p>
              {tac ? (
                <><strong>{tac.total.toLocaleString('pt-BR')} TACs</strong> na base local —{' '}
                {Object.entries(tac.by_source).map(([s, n]) => `${s === 'osmocom' ? 'Osmocom' : s === 'moazeb' ? 'MoazEb' : s}: ${Number(n).toLocaleString('pt-BR')}`).join(' · ')}
                {tac.fourzerotwo_configured ? ' · Fallback FourZeroTwo configurado.' : ' · Fallback FourZeroTwo não configurado (só base local).'}</>
              ) : 'Carregando base TAC…'}
            </p>
            <p style={{ color: 'var(--muted)', fontSize: '.9rem' }}>
              Fontes: Osmocom TAC Database (CC-BY-SA 3.0) e MoazEb tac-database (MIT).
              A base completa (~290 mil TACs) pode ser importada com o botão abaixo.
            </p>
            <div><button className="btn ghost" onClick={importTac}>Importar base TAC completa</button></div>
          </div>
        </>
      )}

      {tab === 'produtos' && (
        <>
          <h2>{pf.id ? 'Editar produto' : 'Novo produto'}</h2>
          <form onSubmit={saveProduct} style={{ maxWidth: 'none' }}>
            <label>Nome</label>
            <input value={pf.name} onChange={e => setPf({ ...pf, name: e.target.value })} required />
            <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
              <div style={{ flex: 1, minWidth: 180 }}>
                <label>Categoria</label>
                <select value={pf.category} onChange={e => setPf({ ...pf, category: e.target.value, subcategory: '' })}>
                  {categories.map(c => <option key={c.slug} value={c.slug}>{c.name}</option>)}
                </select>
              </div>
              <div style={{ flex: 1, minWidth: 180 }}>
                <label>Subcategoria</label>
                <select value={pf.subcategory} onChange={e => setPf({ ...pf, subcategory: e.target.value })}>
                  <option value="">—</option>
                  {subcats.map(s => <option key={s.slug} value={s.slug}>{s.name}</option>)}
                </select>
              </div>
            </div>
            <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
              <div style={{ flex: 1, minWidth: 140 }}>
                <label>Preço (vazio = consultar)</label>
                <input value={pf.price} onChange={e => setPf({ ...pf, price: e.target.value })} />
              </div>
              <div style={{ flex: 1, minWidth: 100 }}>
                <label>Estoque</label>
                <input type="number" min={0} value={pf.stock} onChange={e => setPf({ ...pf, stock: e.target.value })} />
              </div>
              <div style={{ flex: 1, minWidth: 140 }}>
                <label>Garantia (meses)</label>
                <input value={pf.warranty_months} onChange={e => setPf({ ...pf, warranty_months: e.target.value })} />
              </div>
              <div style={{ flex: 1, minWidth: 140 }}>
                <label>Status</label>
                <select value={pf.status} onChange={e => setPf({ ...pf, status: e.target.value })}>
                  <option value="in_stock">Em estoque</option>
                  <option value="out_of_stock">Sem estoque</option>
                </select>
              </div>
            </div>
            <label>Descrição</label>
            <textarea value={pf.description} onChange={e => setPf({ ...pf, description: e.target.value })} />
            <label>Foto do produto</label>
            {pf.image_url && <p><img src={pf.image_url} alt="Foto atual do produto" style={{ maxWidth: 160, borderRadius: 8 }} /></p>}
            <input type="file" accept="image/*" onChange={e => setPhotoFile(e.target.files?.[0] || null)} />
            <small style={{ color: 'var(--muted)' }}>Ou informe a URL de uma imagem:</small>
            <input value={pf.image_url} onChange={e => setPf({ ...pf, image_url: e.target.value })} placeholder="https://…" />
            {photoFile && <p>Arquivo escolhido: {photoFile.name} (será enviado ao salvar)</p>}
            <div style={{ display: 'flex', gap: 8, marginTop: 12 }}>
              <button className="btn">{pf.id ? 'Salvar alterações' : 'Adicionar produto'}</button>
              {pf.id > 0 && <button type="button" className="btn ghost" onClick={() => setPf({ id: 0, name: '', category: 'games', subcategory: 'consoles', price: '', stock: '1', status: 'in_stock', description: '', image_url: '', warranty_months: '' })}>Cancelar edição</button>}
            </div>
          </form>
          <table style={{ marginTop: 16 }}>
            <thead><tr><th></th><th>Produto</th><th>Categoria</th><th>Preço</th><th>Estoque</th><th>Status</th><th></th></tr></thead>
            <tbody>
              {products.map(p => (
                <tr key={p.id}>
                  <td>{p.image_url ? <img src={p.image_url} alt="" style={{ width: 48, height: 48, objectFit: 'cover', borderRadius: 6 }} /> : ''}</td>
                  <td>{p.name}</td>
                  <td>{p.category}{p.subcategory ? ` / ${p.subcategory}` : ''}</td>
                  <td>{brl(p.price)}</td>
                  <td>{p.stock}</td>
                  <td>{p.status}</td>
                  <td>
                    <button className="btn ghost" onClick={() => setPf({
                      id: p.id, name: p.name, category: p.category, subcategory: p.subcategory,
                      price: p.price != null ? String(p.price) : '', stock: String(p.stock),
                      status: p.status, description: p.description, image_url: p.image_url,
                      warranty_months: p.warranty_months != null ? String(p.warranty_months) : '',
                    })}>Editar</button>{' '}
                    <button className="btn ghost" onClick={() => deleteProduct(p.id)}>Excluir</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}

      {tab === 'categorias' && (
        <>
          <h2>Categorias e subcategorias</h2>
          {categories.map(c => (
            <div key={c.slug} style={{ marginBottom: 8 }}>
              <strong>{c.name}</strong> <small style={{ color: 'var(--muted)' }}>({c.slug})</small>
              <ul>{c.children.map(s => <li key={s.slug}>{s.name} <small style={{ color: 'var(--muted)' }}>({s.slug})</small></li>)}</ul>
            </div>
          ))}
          <form onSubmit={createCategory} style={{ display: 'flex', gap: 8, flexWrap: 'wrap', maxWidth: 'none' }}>
            <input placeholder="Nome da categoria ou subcategoria" value={cf.name} onChange={e => setCf({ ...cf, name: e.target.value })} required style={{ flex: 2, minWidth: 200 }} />
            <select value={cf.parent_id} onChange={e => setCf({ ...cf, parent_id: e.target.value })} style={{ width: 220 }}>
              <option value="">Categoria principal</option>
              {categories.map(c => <option key={c.id} value={c.id}>Subcategoria de {c.name}</option>)}
            </select>
            <button className="btn">Criar</button>
          </form>
          <p style={{ color: 'var(--muted)' }}>Para excluir uma categoria, use a API: DELETE /api/admin/categories/{"{id}"} (só permite se não tiver subcategorias nem produtos).</p>
        </>
      )}

      {tab === 'conta' && (
        <>
          <h2>Alterar senha</h2>
          <form onSubmit={changePassword}>
            <label>Senha atual</label>
            <input type="password" value={pw.current} onChange={e => setPw({ ...pw, current: e.target.value })} required />
            <label>Nova senha (mínimo 8 caracteres)</label>
            <input type="password" value={pw.next} onChange={e => setPw({ ...pw, next: e.target.value })} required />
            <button className="btn" style={{ marginTop: 16 }}>Alterar senha</button>
          </form>
        </>
      )}
    </section>
  )
}
