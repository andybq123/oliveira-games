import { useEffect, useState } from 'react'
import { authHeaders, brl, fetchCategories, lookupImei, type CashEntry, type Category, type Customer, type PrinterSettings, type Product, type ServiceItem, type StoreSettings } from '../api'
import { Logo } from '../App'
import PrintSheet, { type PrintOSData } from './PrintOS'

const STATUSES = ['recebido', 'em_analise', 'aguardando_aprovacao', 'aprovado', 'aguardando_peca', 'em_reparo', 'pronto', 'entregue', 'cancelado']
const STATUS_LABELS: Record<string, string> = {
  recebido: 'Recebido', em_analise: 'Em análise', aguardando_aprovacao: 'Aguardando aprovação',
  aprovado: 'Aprovado', aguardando_peca: 'Aguardando peça',
  em_reparo: 'Em reparo', pronto: 'Pronto para retirada', entregue: 'Entregue', cancelado: 'Cancelado',
}
const DEVICE_TYPES = ['celular', 'console', 'computador', 'outros']
const DEVICE_LABELS: Record<string, string> = { celular: 'Celular', console: 'Console', computador: 'Computador', outros: 'Outros' }
const CHECKLIST_FIELDS = [
  ['tela', 'Tela'], ['traseira', 'Traseira'], ['botoes', 'Botões'],
  ['bateria', 'Bateria'], ['acessorios', 'Acessórios entregues'], ['observacoes', 'Observações'],
] as const
const SALE_STATUSES = ['pendente', 'pago', 'cancelado', 'entregue']
const PAYMENTS = ['dinheiro', 'pix', 'cartao', 'mercado_pago']

interface OSRow {
  id: number; protocol: string; device_type: string; brand: string; model: string;
  problem: string; status: string; status_label: string; diagnosis: string; notes: string;
  price_estimate: number | null; price_final: number | null; total: number;
  technician: string; checklist: Record<string, string>; labor_price: number;
  discount: number; warranty_days: number; paid: boolean; payment_method: string;
  services: { id: number; service_id: number | null; name: string; price: number }[];
  parts: { id: number; product_id: number; name: string; qty: number; unit_price: number; total: number }[];
  customer: { id: number; name: string; phone: string; email?: string; cpf?: string; address?: string };
  photos: string[]; created_by: string; serial_imei: string; budget_url?: string;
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

type Tab = 'resumo' | 'vendas' | 'os' | 'produtos' | 'categorias' | 'servicos' | 'clientes' | 'caixa' | 'usuarios' | 'loja' | 'conta'

export default function Admin() {
  const [token, setToken] = useState(localStorage.getItem('og_token') || '')
  const [username, setUsername] = useState('')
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
  const [osf, setOsf] = useState({ customer_name: '', customer_phone: '', customer_cpf: '', device_type: 'celular', brand: '', model: '', serial_imei: '', problem: '', price_estimate: '', technician: '', labor_price: '', discount: '', warranty_days: '90', checklist: {} as Record<string, string> })
  const [osServices, setOsServices] = useState<number[]>([])
  const [osServicePick, setOsServicePick] = useState('')
  const [osPartPick, setOsPartPick] = useState('')
  const [osPartQty, setOsPartQty] = useState(1)
  // serviços fixos (tabela de preços)
  const [services, setServices] = useState<ServiceItem[]>([])
  const [svf, setSvf] = useState({ id: 0, name: '', device_type: 'celular', price: '', active: true })
  // clientes
  const [customers, setCustomers] = useState<Customer[]>([])
  const [cuf, setCuf] = useState({ id: 0, name: '', phone: '', email: '', cpf: '', address: '' })
  // caixa
  const [cash, setCash] = useState<CashEntry[]>([])
  const [cashSummary, setCashSummary] = useState<{ date_from: string; date_to: string; entradas: number; saidas: number; saldo: number; by_method: Record<string, number>; entries_count: number; os_pagas: number; os_total: number; ticket_medio_os: number } | null>(null)
  const [cashDate, setCashDate] = useState(new Date().toISOString().slice(0, 10))
  const [cashf, setCashf] = useState({ kind: 'saida', amount: '', method: 'dinheiro', description: '' })
  // impressora térmica + impressão da OS
  const [printer, setPrinter] = useState<PrinterSettings | null>(null)
  const [printf, setPrintf] = useState<PrinterSettings>({ name: 'Impressora térmica', width_mm: 80, auto_print: false, copies: 2, qz_host: 'localhost', qz_port: 8181 })
  const [printData, setPrintData] = useState<PrintOSData | null>(null)
  // adicionar serviço/peça numa OS já aberta
  const [addServicePick, setAddServicePick] = useState('')
  const [addPartPick, setAddPartPick] = useState('')
  const [addPartQty, setAddPartQty] = useState(1)
  const [imeiMsg, setImeiMsg] = useState('')
  const [imeiOk, setImeiOk] = useState('')
  // pedidos de orçamento + base TAC
  const [budgets, setBudgets] = useState<{ id: number; name: string; phone: string; device_type: string; brand: string; model: string; problem: string; status: string; created_at: string | null }[]>([])
  const [tac, setTac] = useState<{ total: number; by_source: Record<string, number>; fourzerotwo_configured: boolean } | null>(null)
  // troca de senha
  const [pw, setPw] = useState({ current: '', next: '' })
  // usuários da loja (v5: só admin cria/edita — não há auto-cadastro)
  const [users, setUsers] = useState<{ id: number; username: string; email: string; name: string; is_admin: boolean; active: boolean }[]>([])
  const [uf, setUf] = useState({ id: 0, username: '', name: '', email: '', password: '', is_admin: false })
  // configurações da loja (v5: aba Loja)
  const [store, setStore] = useState<StoreSettings | null>(null)
  const [storef, setStoref] = useState<StoreSettings>({ name: '', whatsapp_number: '', whatsapp_display: '', email: '', address: '', cep: '', reference: '', hours: '', instagram: '', instagram_url: '', facebook_url: '', cnpj: '', welcome_message: '', since: '' })

  const load = async () => {
    const h = authHeaders()
    const [s, o, p, c, v, b, t, sv, cu, ca, cs, pr, us, st] = await Promise.all([
      fetch('/api/admin/stats', { headers: h }),
      fetch('/api/admin/os', { headers: h }),
      fetch('/api/admin/products', { headers: h }),
      fetch('/api/admin/categories', { headers: h }),
      fetch('/api/admin/sales', { headers: h }),
      fetch('/api/admin/budget-requests', { headers: h }),
      fetch('/api/admin/tac/status', { headers: h }),
      fetch('/api/admin/services', { headers: h }),
      fetch('/api/admin/customers', { headers: h }),
      fetch('/api/admin/cash', { headers: h }),
      fetch(`/api/admin/cash/summary?date_from=${cashDate}&date_to=${cashDate}`, { headers: h }),
      fetch('/api/admin/printer', { headers: h }),
      fetch('/api/admin/users', { headers: h }),
      fetch('/api/admin/store-settings', { headers: h }),
    ])
    if (s.ok) setStats(await s.json())
    if (o.ok) setOsList(await o.json())
    if (p.ok) setProducts(await p.json())
    if (c.ok) setCategories(await c.json())
    if (v.ok) setSales(await v.json())
    if (b.ok) setBudgets(await b.json())
    if (t.ok) setTac(await t.json())
    if (sv.ok) setServices(await sv.json())
    if (cu.ok) setCustomers(await cu.json())
    if (ca.ok) setCash(await ca.json())
    if (cs.ok) setCashSummary(await cs.json())
    if (pr.ok) { const d = await pr.json(); setPrinter(d); setPrintf(d) }
    if (us.ok) setUsers(await us.json())
    if (st.ok) { const d = await st.json(); setStore(d); setStoref(d) }
  }
  useEffect(() => { if (token) { load(); fetchCategories().then(setCategories) } }, [token]) // eslint-disable-line

  const login = async (e: React.FormEvent) => {
    e.preventDefault(); setError('')
    let r: Response
    try {
      r = await fetch('/api/admin/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ username: username.trim(), password }) })
    } catch {
      setError('Sem conexão com o servidor. Verifique a internet ou se o sistema está no ar.'); return
    }
    if (!r.ok) {
      // v5.4: só 401 é senha errada; o resto (servidor fora, usuário desativado) mostra o motivo real
      const d = await r.json().catch(() => null) as { detail?: unknown } | null
      const detail = d && typeof d.detail === 'string' ? d.detail : ''
      if (r.status === 401) setError(detail || 'Usuário ou senha inválidos.')
      else if (r.status === 403) setError(detail || 'Usuário desativado. Fale com o administrador.')
      else setError(`O servidor não respondeu direito (erro ${r.status}). Tente de novo em instantes.`)
      return
    }
    const d = await r.json()
    localStorage.setItem('og_token', d.token)
    setToken(d.token)
  }

  const api = async (url: string, method: string, body?: unknown) => {
    const r = await fetch(url, { method, headers: authHeaders(), body: body === undefined ? undefined : JSON.stringify(body) })
    return r
  }

  const saveUser = async (e: React.FormEvent) => {
    e.preventDefault(); setError('')
    if (uf.id > 0) {
      const body: Record<string, unknown> = { name: uf.name, email: uf.email, is_admin: uf.is_admin }
      if (uf.password) body.password = uf.password
      const r = await api(`/api/admin/users/${uf.id}`, 'PUT', body)
      if (!r.ok) { const d = await r.json().catch(() => ({})); setError(d.detail || 'Falha ao salvar o usuário.'); return }
      setOk('Usuário atualizado.')
    } else {
      const r = await api('/api/admin/users', 'POST', { username: uf.username, name: uf.name, email: uf.email, password: uf.password, is_admin: uf.is_admin })
      if (!r.ok) { const d = await r.json().catch(() => ({})); setError(d.detail || 'Falha ao criar o usuário.'); return }
      setOk('Usuário criado. Ele já pode entrar com o usuário e a senha definidos.')
    }
    setUf({ id: 0, username: '', name: '', email: '', password: '', is_admin: false })
    load()
  }
  const toggleUserActive = async (u: { id: number; username: string; active: boolean }) => {
    const r = await api(`/api/admin/users/${u.id}`, 'PUT', { active: !u.active })
    if (!r.ok) { const d = await r.json().catch(() => ({})); setError(d.detail || 'Falha ao alterar o usuário.'); return }
    setOk(u.active ? 'Usuário desativado.' : 'Usuário ativado.')
    load()
  }
  const deleteUser = async (u: { id: number; username: string }) => {
    if (!confirm(`Excluir o usuário ${u.username}?`)) return
    const r = await api(`/api/admin/users/${u.id}`, 'DELETE')
    if (!r.ok) { const d = await r.json().catch(() => ({})); setError(d.detail || 'Falha ao excluir o usuário.'); return }
    setOk('Usuário excluído.')
    load()
  }
  const saveStore = async (e: React.FormEvent) => {
    e.preventDefault(); setError('')
    const r = await api('/api/admin/store-settings', 'PUT', storef)
    if (!r.ok) { const d = await r.json().catch(() => ({})); setError(d.detail || 'Falha ao salvar os dados da loja.'); return }
    const d = await r.json(); setStore(d); setStoref(d)
    setOk('Dados da loja salvos. O site e a impressão da OS já usam os novos dados.')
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
      technician: osDetail.technician, checklist: osDetail.checklist,
      labor_price: osDetail.labor_price, discount: osDetail.discount,
      warranty_days: osDetail.warranty_days, paid: osDetail.paid,
      payment_method: osDetail.payment_method,
    })
    if (r.ok) { setOk('OS atualizada.'); setOsDetail(null); load() } else setError('Falha ao salvar a OS.')
  }

  const printOs = async (id: number) => {
    const r = await fetch(`/api/admin/os/${id}/print`, { headers: authHeaders() })
    if (r.ok) setPrintData(await r.json())
    else setError('Falha ao carregar os dados de impressão da OS.')
  }

  const addOsService = async () => {
    if (!osDetail || !addServicePick) return
    const r = await api(`/api/admin/os/${osDetail.id}/services`, 'POST', { service_id: parseInt(addServicePick, 10) })
    if (r.ok) { setOsDetail(await r.json()); setAddServicePick(''); load() } else setError('Falha ao adicionar o serviço.')
  }

  const addOsPart = async () => {
    if (!osDetail || !addPartPick) return
    const r = await api(`/api/admin/os/${osDetail.id}/parts`, 'POST', { product_id: parseInt(addPartPick, 10), qty: addPartQty })
    if (r.ok) { setOsDetail(await r.json()); setAddPartPick(''); load() } else setError('Falha ao adicionar a peça (produto sem preço?).')
  }

  const removeOsService = async (itemId: number) => {
    if (!osDetail) return
    const r = await api(`/api/admin/os/${osDetail.id}/services/${itemId}`, 'DELETE')
    if (r.ok) { setOsDetail(await r.json()); load() }
  }

  const removeOsPart = async (itemId: number) => {
    if (!osDetail) return
    const r = await api(`/api/admin/os/${osDetail.id}/parts/${itemId}`, 'DELETE')
    if (r.ok) { setOsDetail(await r.json()); load() }
  }

  const saveService = async (e: React.FormEvent) => {
    e.preventDefault(); setError('')
    const body = { name: svf.name, device_type: svf.device_type, price: parseFloat(svf.price || '0'), active: svf.active }
    const r = svf.id
      ? await api(`/api/admin/services/${svf.id}`, 'PUT', body)
      : await api('/api/admin/services', 'POST', body)
    if (!r.ok) { setError('Falha ao salvar o serviço.'); return }
    setSvf({ id: 0, name: '', device_type: 'celular', price: '', active: true })
    setOk('Serviço salvo na tabela de preços.')
    load()
  }

  const deleteService = async (id: number) => {
    if (!confirm('Excluir este serviço? Se já foi usado em OS, ele só será desativado.')) return
    const r = await api(`/api/admin/services/${id}`, 'DELETE')
    if (r.ok) { setOk('Serviço excluído/desativado.'); load() } else setError('Falha ao excluir o serviço.')
  }

  const saveCustomer = async (e: React.FormEvent) => {
    e.preventDefault(); setError('')
    const body = { name: cuf.name, phone: cuf.phone, email: cuf.email, cpf: cuf.cpf, address: cuf.address }
    const r = cuf.id
      ? await api(`/api/admin/customers/${cuf.id}`, 'PUT', body)
      : await api('/api/admin/customers', 'POST', body)
    if (!r.ok) {
      const d = await r.json().catch(() => ({}))
      setError(d.detail || 'Falha ao salvar o cliente (CPF inválido?).')
      return
    }
    setCuf({ id: 0, name: '', phone: '', email: '', cpf: '', address: '' })
    setOk('Cliente salvo.')
    load()
  }

  const createCashEntry = async (e: React.FormEvent) => {
    e.preventDefault(); setError('')
    const r = await api('/api/admin/cash', 'POST', {
      kind: cashf.kind, amount: parseFloat(cashf.amount || '0'),
      method: cashf.method, description: cashf.description,
    })
    if (!r.ok) { setError('Falha ao lançar no caixa (valor precisa ser maior que zero).'); return }
    setCashf({ kind: 'saida', amount: '', method: 'dinheiro', description: '' })
    setOk('Lançamento registrado no caixa.')
    load()
  }

  const savePrinter = async (e: React.FormEvent) => {
    e.preventDefault(); setError('')
    const r = await api('/api/admin/printer', 'PUT', printf)
    if (!r.ok) { setError('Falha ao salvar a impressora.'); return }
    setOk('Configuração da impressora térmica salva.')
    load()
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
    const parts = osPartPick ? [{ product_id: parseInt(osPartPick, 10), qty: osPartQty }] : []
    const r = await api('/api/admin/os', 'POST', {
      customer_name: osf.customer_name, customer_phone: osf.customer_phone,
      customer_cpf: osf.customer_cpf,
      device_type: osf.device_type, brand: osf.brand, model: osf.model,
      serial_imei: osf.serial_imei, problem: osf.problem,
      price_estimate: osf.price_estimate ? parseFloat(osf.price_estimate) : null,
      technician: osf.technician, checklist: osf.checklist,
      labor_price: osf.labor_price ? parseFloat(osf.labor_price) : 0,
      discount: osf.discount ? parseFloat(osf.discount) : 0,
      warranty_days: osf.warranty_days ? parseInt(osf.warranty_days, 10) : 90,
      services: osServices.map(id => ({ service_id: id })),
      parts,
    })
    if (!r.ok) {
      const d = await r.json().catch(() => ({}))
      setError(d.detail || 'Falha ao abrir a OS. Confira nome, telefone e problema.')
      return
    }
    const d = await r.json()
    setOsf({ customer_name: '', customer_phone: '', customer_cpf: '', device_type: 'celular', brand: '', model: '', serial_imei: '', problem: '', price_estimate: '', technician: '', labor_price: '', discount: '', warranty_days: '90', checklist: {} })
    setOsServices([]); setOsServicePick(''); setOsPartPick('')
    setOk(`OS ${d.protocol} aberta. Protocolo enviado ao cliente no WhatsApp.`)
    load()
    if (d.auto_print) printOs(d.os_id)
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
      <div className="login-wrap">
        <div className="login-card">
          <Logo />
          <h1>Área da loja</h1>
          <p className="muted" style={{ margin: 0 }}>Acesso restrito à equipe da Oliveira Games.</p>
          <form onSubmit={login}>
            <label htmlFor="login-user">Usuário</label><input id="login-user" value={username} onChange={e => setUsername(e.target.value)} autoComplete="username" autoCapitalize="none" autoCorrect="off" spellCheck={false} placeholder="admin" />
            <label htmlFor="login-pass">Senha</label><input id="login-pass" value={password} onChange={e => setPassword(e.target.value)} type="password" autoComplete="current-password" autoCapitalize="none" autoCorrect="off" spellCheck={false} />
            <button className="btn">Entrar</button>
          </form>
          {error && <p className="error">{error}</p>}
        </div>
      </div>
    )
  }

  const NAV: { group: string; items: { id: Tab; label: string; icon: string; count?: number }[] }[] = [
    { group: 'Operação', items: [
      { id: 'resumo', label: 'Resumo', icon: '📊' },
      { id: 'os', label: 'Assistência', icon: '🛠️', ...(stats ? { count: stats.os_abertas } : {}) },
      { id: 'clientes', label: 'Clientes', icon: '👥' },
      { id: 'vendas', label: 'Vendas', icon: '🧾' },
      { id: 'caixa', label: 'Caixa', icon: '💰' },
    ] },
    { group: 'Catálogo', items: [
      { id: 'servicos', label: 'Serviços', icon: '🔧' },
      { id: 'produtos', label: 'Produtos', icon: '📦' },
      { id: 'categorias', label: 'Categorias', icon: '🗂️' },
    ] },
    { group: 'Configurações', items: [
      { id: 'loja', label: 'Loja e impressora', icon: '🏪' },
      { id: 'usuarios', label: 'Usuários', icon: '🔐' },
      { id: 'conta', label: 'Minha conta', icon: '👤' },
    ] },
  ]
  const current = NAV.flatMap(g => g.items).find(i => i.id === tab)
  const logout = () => { localStorage.removeItem('og_token'); setToken('') }

  return (
    <div className="admin-shell">
      <aside className="admin-side">
        <div className="who"><b>Oliveira Games</b><small>Painel da loja</small></div>
        <nav aria-label="Painel">
          {NAV.map(g => (
            <div className="side-group" key={g.group}>
              <span>{g.group}</span>
              {g.items.map(i => (
                <button key={i.id} className={`side-link${tab === i.id ? ' active' : ''}`} onClick={() => { setTab(i.id); setOk(''); setError('') }}>
                  <span aria-hidden>{i.icon}</span>{i.label}{i.count ? <span className="count">{i.count}</span> : null}
                </button>
              ))}
            </div>
          ))}
          <div className="side-group">
            <span>Sessão</span>
            <button className="side-link" onClick={logout}><span aria-hidden>🚪</span>Sair</button>
          </div>
        </nav>
      </aside>
      <section className="admin-main">
      <div className="admin-title"><h1>{current?.label || 'Painel'}</h1></div>
      {ok && <p className="ok-msg">{ok}</p>}
      {error && <p className="error">{error}</p>}
      {printData && <PrintSheet data={printData} onClose={() => setPrintData(null)} />}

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
          <div className="table-wrap"><table>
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
          </table></div>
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
                <label>CPF do cliente (opcional)</label>
                <input value={osf.customer_cpf} onChange={e => setOsf({ ...osf, customer_cpf: e.target.value })} placeholder="000.000.000-00" />
              </div>
              <div>
                <label>Técnico responsável</label>
                <input value={osf.technician} onChange={e => setOsf({ ...osf, technician: e.target.value })} placeholder="Nome do técnico" />
              </div>
              <div>
                <label>{osf.device_type === 'celular' ? 'IMEI (15 dígitos)' : 'Nº de série'}</label>
                <div style={{ display: 'flex', gap: 8 }}>
                  <input value={osf.serial_imei} onChange={e => setOsf({ ...osf, serial_imei: e.target.value })} placeholder={osf.device_type === 'celular' ? 'Ex.: 356938035643809' : 'Ex.: CFI-2114A'} />
                  {osf.device_type === 'celular' && <button className="btn yellow" type="button" onClick={lookupImeiForOs} style={{ whiteSpace: 'nowrap' }}>Consultar IMEI</button>}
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
            <h3 style={{ marginTop: 16 }}>Checklist de entrada — estado físico do aparelho</h3>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
              {CHECKLIST_FIELDS.map(([key, label]) => (
                <div key={key}>
                  <label>{label}</label>
                  <input value={osf.checklist[key] || ''} onChange={e => setOsf({ ...osf, checklist: { ...osf.checklist, [key]: e.target.value } })} placeholder={key === 'acessorios' ? 'Ex.: capa, carregador' : key === 'observacoes' ? 'Ex.: riscos na lateral' : 'Ex.: ok, trincada, riscada…'} />
                </div>
              ))}
            </div>
            <h3 style={{ marginTop: 16 }}>Serviços da tabela de preços</h3>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <select value={osServicePick} onChange={e => setOsServicePick(e.target.value)} style={{ flex: 2, minWidth: 220 }}>
                <option value="">Escolha um serviço…</option>
                {services.filter(s => s.active && (s.device_type === osf.device_type || s.device_type === 'outros')).map(s => <option key={s.id} value={s.id}>{s.name} — {brl(s.price)}</option>)}
              </select>
              <button type="button" className="btn ghost" onClick={() => { if (osServicePick && !osServices.includes(parseInt(osServicePick, 10))) setOsServices([...osServices, parseInt(osServicePick, 10)]) }}>Adicionar serviço</button>
            </div>
            {osServices.length > 0 && (
              <ul>{osServices.map(id => {
                const s = services.find(x => x.id === id)
                return <li key={id}>{s?.name} — {brl(s?.price)} <button type="button" onClick={() => setOsServices(osServices.filter(x => x !== id))}>remover</button></li>
              })}</ul>
            )}
            <h3 style={{ marginTop: 16 }}>Peça do estoque (opcional)</h3>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <select value={osPartPick} onChange={e => setOsPartPick(e.target.value)} style={{ flex: 2, minWidth: 220 }}>
                <option value="">Nenhuma peça…</option>
                {products.filter(p => p.price).map(p => <option key={p.id} value={p.id}>{p.name} — {brl(p.price)} (estoque {p.stock})</option>)}
              </select>
              <input type="number" min={1} value={osPartQty} onChange={e => setOsPartQty(parseInt(e.target.value || '1', 10))} style={{ width: 90 }} aria-label="Quantidade da peça" />
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 12 }}>
              <div>
                <label>Mão de obra (R$)</label>
                <input type="number" step="0.01" value={osf.labor_price} onChange={e => setOsf({ ...osf, labor_price: e.target.value })} placeholder="0,00" />
              </div>
              <div>
                <label>Desconto (R$)</label>
                <input type="number" step="0.01" value={osf.discount} onChange={e => setOsf({ ...osf, discount: e.target.value })} placeholder="0,00" />
              </div>
              <div>
                <label>Garantia do serviço (dias)</label>
                <input type="number" value={osf.warranty_days} onChange={e => setOsf({ ...osf, warranty_days: e.target.value })} placeholder="90" />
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
          <div className="table-wrap"><table>
            <thead><tr><th>Protocolo</th><th>Cliente</th><th>Aparelho</th><th>Problema</th><th>Status</th><th></th></tr></thead>
            <tbody>
              {filteredOs.map(o => (
                <tr key={o.id}>
                  <td><b>{o.protocol}</b><br /><span className={`status-pill s-${o.status}`}>{STATUS_LABELS[o.status] || o.status}</span></td>
                  <td>{o.customer.name}<br /><small style={{ color: 'var(--muted)' }}>{o.customer.phone}</small></td>
                  <td>{o.brand} {o.model} ({o.device_type})</td>
                  <td>{o.problem}</td>
                  <td>
                    <select value={o.status} onChange={e => updateOsStatus(o.id, e.target.value)}>
                      {STATUSES.map(s => <option key={s} value={s}>{STATUS_LABELS[s]}</option>)}
                    </select>
                    {o.status === 'pronto' && <div><small>✅ cliente avisado no WhatsApp</small></div>}
                  </td>
                  <td><button className="btn ghost sm" onClick={() => openOs(o.id)}>Detalhes</button></td>
                </tr>
              ))}
            </tbody>
          </table></div>
          {filteredOs.length === 0 && <p>Nenhuma OS encontrada.</p>}
          {osDetail && (
            <div className="card" style={{ marginTop: 16 }}>
              <h2>{osDetail.protocol} — {osDetail.brand} {osDetail.model}</h2>
              <p>Cliente: {osDetail.customer.name} — {osDetail.customer.phone}
                {osDetail.customer.cpf ? ` — CPF ${osDetail.customer.cpf}` : ''}</p>
              <p>Problema: {osDetail.problem}</p>
              {osDetail.checklist && Object.entries(osDetail.checklist).filter(([, v]) => v).length > 0 && (
                <p>Checklist de entrada: {Object.entries(osDetail.checklist).filter(([, v]) => v).map(([k, v]) => `${k}: ${v}`).join(' · ')}</p>
              )}
              <h3>Serviços</h3>
              {osDetail.services.length === 0 ? <p>Nenhum serviço adicionado.</p> : (
                <ul>{osDetail.services.map(s => <li key={s.id}>{s.name} — {brl(s.price)} <button type="button" onClick={() => removeOsService(s.id)}>remover</button></li>)}</ul>
              )}
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                <select value={addServicePick} onChange={e => setAddServicePick(e.target.value)} style={{ flex: 2, minWidth: 200 }}>
                  <option value="">Adicionar serviço da tabela…</option>
                  {services.filter(s => s.active && (s.device_type === osDetail.device_type || s.device_type === 'outros')).map(s => <option key={s.id} value={s.id}>{s.name} — {brl(s.price)}</option>)}
                </select>
                <button type="button" className="btn ghost" onClick={addOsService}>Adicionar</button>
              </div>
              <h3 style={{ marginTop: 12 }}>Peças utilizadas</h3>
              {osDetail.parts.length === 0 ? <p>Nenhuma peça. A baixa de estoque acontece ao marcar a OS como entregue.</p> : (
                <ul>{osDetail.parts.map(p => <li key={p.id}>{p.qty}x {p.name} — {brl(p.total)} <button type="button" onClick={() => removeOsPart(p.id)}>remover</button></li>)}</ul>
              )}
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                <select value={addPartPick} onChange={e => setAddPartPick(e.target.value)} style={{ flex: 2, minWidth: 200 }}>
                  <option value="">Adicionar peça do estoque…</option>
                  {products.filter(p => p.price).map(p => <option key={p.id} value={p.id}>{p.name} — {brl(p.price)} (estoque {p.stock})</option>)}
                </select>
                <input type="number" min={1} value={addPartQty} onChange={e => setAddPartQty(parseInt(e.target.value || '1', 10))} style={{ width: 90 }} aria-label="Quantidade da peça" />
                <button type="button" className="btn ghost" onClick={addOsPart}>Adicionar</button>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 12 }}>
                <div>
                  <label>Mão de obra (R$)</label>
                  <input type="number" step="0.01" value={osDetail.labor_price} onChange={e => setOsDetail({ ...osDetail, labor_price: parseFloat(e.target.value || '0') })} />
                </div>
                <div>
                  <label>Desconto (R$)</label>
                  <input type="number" step="0.01" value={osDetail.discount} onChange={e => setOsDetail({ ...osDetail, discount: parseFloat(e.target.value || '0') })} />
                </div>
                <div>
                  <label>Garantia (dias)</label>
                  <input type="number" value={osDetail.warranty_days} onChange={e => setOsDetail({ ...osDetail, warranty_days: parseInt(e.target.value || '90', 10) })} />
                </div>
              </div>
              <p><strong>Total da OS: {brl(osDetail.total)}</strong> (serviços + peças + mão de obra − desconto)</p>
              <label>Técnico responsável</label>
              <input value={osDetail.technician} onChange={e => setOsDetail({ ...osDetail, technician: e.target.value })} />
              <label>Diagnóstico</label>
              <textarea value={osDetail.diagnosis} onChange={e => setOsDetail({ ...osDetail, diagnosis: e.target.value })} />
              <label>Valor final (R$) — deixe em branco para usar o total calculado</label>
              <input type="number" step="0.01" value={osDetail.price_final ?? ''} onChange={e => setOsDetail({ ...osDetail, price_final: e.target.value ? parseFloat(e.target.value) : null })} />
              <label>Observações internas (não aparecem para o cliente)</label>
              <textarea value={osDetail.notes} onChange={e => setOsDetail({ ...osDetail, notes: e.target.value })} />
              <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', alignItems: 'end' }}>
                <div style={{ flex: 1, minWidth: 160 }}>
                  <label>
                    <input type="checkbox" checked={osDetail.paid} onChange={e => setOsDetail({ ...osDetail, paid: e.target.checked })} style={{ width: 'auto' }} /> Cliente pagou
                  </label>
                </div>
                <div style={{ flex: 1, minWidth: 160 }}>
                  <label>Método de pagamento</label>
                  <select value={osDetail.payment_method} onChange={e => setOsDetail({ ...osDetail, payment_method: e.target.value })}>
                    <option value="">—</option>
                    <option value="dinheiro">Dinheiro</option>
                    <option value="pix">Pix</option>
                    <option value="cartao_debito">Cartão débito</option>
                    <option value="cartao_credito">Cartão crédito</option>
                  </select>
                </div>
              </div>
              <p style={{ color: 'var(--muted)', fontSize: '.9rem' }}>Ao marcar a OS como <strong>entregue</strong> e <strong>paga</strong>, o valor entra automaticamente no caixa (aba Caixa).</p>
              <label>Status</label>
              <select value={osDetail.status} onChange={e => setOsDetail({ ...osDetail, status: e.target.value })}>
                {STATUSES.map(s => <option key={s} value={s}>{STATUS_LABELS[s]}</option>)}
              </select>
              <h3>Histórico</h3>
              <ul className="timeline">
                {osDetail.history.map((h, i) => <li key={i} className="done">{h.status_label}{h.note ? ` — ${h.note}` : ''} <small>({h.created_at?.slice(0, 16).replace('T', ' ')})</small></li>)}
              </ul>
              <h3>Fotos do aparelho</h3>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
                {osDetail.photos.map(ph => (
                  <div key={ph} style={{ position: 'relative' }}>
                    <a href={ph} target="_blank" rel="noreferrer"><img src={ph} alt="Foto do aparelho" style={{ width: 88, height: 88, objectFit: 'cover', borderRadius: 8, border: '1px solid var(--border)' }} /></a>
                    <button className="btn danger sm" aria-label="Remover foto" style={{ position: 'absolute', top: 2, right: 2, padding: '2px 7px' }} onClick={async () => {
                      if (!confirm('Remover esta foto?')) return
                      const r = await api(`/api/admin/os/${osDetail.id}/photos?path=${encodeURIComponent(ph)}`, 'DELETE')
                      if (r.ok) { const d = await r.json(); setOsDetail({ ...osDetail, photos: d.photos }) }
                    }}>×</button>
                  </div>
                ))}
                <label className="btn ghost sm" style={{ cursor: 'pointer' }}>📷 Adicionar fotos
                  <input type="file" accept="image/jpeg,image/png,image/webp" capture="environment" multiple style={{ display: 'none' }} onChange={async e => {
                    const files = Array.from(e.target.files || []); e.target.value = ''
                    if (!files.length) return
                    const fd = new FormData(); files.forEach(f => fd.append('photos', f))
                    const h = authHeaders() as Record<string, string>; delete h['Content-Type']
                    const r = await fetch(`/api/admin/os/${osDetail.id}/photos`, { method: 'POST', headers: h, body: fd })
                    const d = await r.json().catch(() => ({}))
                    if (!r.ok) { setError(d.detail || 'Falha ao enviar as fotos.'); return }
                    setOsDetail({ ...osDetail, photos: d.photos }); setOk('Fotos adicionadas.')
                  }} />
                </label>
              </div>
              <h3>Orçamento para o cliente</h3>
              <p style={{ color: 'var(--muted)', marginTop: 0 }}>Envia um link para o cliente ver os valores e aprovar ou recusar. A OS passa para "Aguardando aprovação".</p>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
                <button className="btn yellow sm" onClick={async () => {
                  setError('')
                  const r = await api(`/api/admin/os/${osDetail.id}/budget-link`, 'POST', { send_whatsapp: true })
                  const d = await r.json().catch(() => ({}))
                  if (!r.ok) { setError(d.detail || 'Falha ao gerar o orçamento.'); return }
                  setOsDetail(d)
                  setOk(d.whatsapp_status === 'sent' ? 'Orçamento enviado no WhatsApp do cliente.' : 'Link gerado. O WhatsApp automático não está ativo: copie o link e envie ao cliente.')
                  load()
                }}>📨 Enviar orçamento por link</button>
                {osDetail.budget_url && <>
                  <button className="btn ghost sm" onClick={() => { navigator.clipboard?.writeText(osDetail.budget_url!); setOk('Link copiado.') }}>Copiar link</button>
                  <a className="btn ghost sm" target="_blank" rel="noreferrer" href={`https://wa.me/${osDetail.customer.phone.replace(/\D/g, '')}?text=${encodeURIComponent(`Olá! Veja e aprove o orçamento da OS ${osDetail.protocol}: ${osDetail.budget_url}`)}`}>Abrir no WhatsApp</a>
                </>}
              </div>
              <div style={{ display: 'flex', gap: 8, marginTop: 12, flexWrap: 'wrap' }}>
                <button className="btn" onClick={saveOsDetail}>Salvar</button>
                <button className="btn yellow" onClick={async () => { const r = await api(`/api/admin/os/${osDetail.id}/ready`, 'POST'); if (r.ok) { setOk('OS marcada como pronta e cliente avisado.'); setOsDetail(null); load() } }}>Marcar pronta</button>
                <button className="btn" onClick={() => printOs(osDetail.id)}>🖨️ Imprimir OS</button>
                <button className="btn ghost" onClick={() => setOsDetail(null)}>Fechar</button>
              </div>
            </div>
          )}

          <h2 style={{ marginTop: 28 }}>Pedidos de orçamento do site</h2>
          <p style={{ color: 'var(--muted)' }}>Pedidos feitos pelo site público. Não são OS — quando o cliente trouxer o aparelho, abra a OS acima.</p>
          {budgets.length === 0 ? <p>Nenhum pedido de orçamento.</p> : (
            <div className="table-wrap"><table>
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
            </table></div>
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

      {tab === 'servicos' && (
        <>
          <h2>Tabela de serviços fixos</h2>
          <p style={{ color: 'var(--muted)' }}>Preços de referência para celular, console e computador. O valor pode ser ajustado na OS — OS antigas guardam o preço da época.</p>
          <form onSubmit={saveService} style={{ maxWidth: 'none' }}>
            <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
              <div style={{ flex: 2, minWidth: 200 }}>
                <label>Nome do serviço</label>
                <input value={svf.name} onChange={e => setSvf({ ...svf, name: e.target.value })} placeholder="Ex.: Troca de bateria" required />
              </div>
              <div style={{ flex: 1, minWidth: 160 }}>
                <label>Tipo de aparelho</label>
                <select value={svf.device_type} onChange={e => setSvf({ ...svf, device_type: e.target.value })}>
                  {DEVICE_TYPES.map(d => <option key={d} value={d}>{DEVICE_LABELS[d]}</option>)}
                </select>
              </div>
              <div style={{ flex: 1, minWidth: 120 }}>
                <label>Preço (R$)</label>
                <input type="number" step="0.01" value={svf.price} onChange={e => setSvf({ ...svf, price: e.target.value })} required />
              </div>
            </div>
            <div style={{ display: 'flex', gap: 8, marginTop: 12, alignItems: 'center' }}>
              <button className="btn">{svf.id ? 'Salvar alterações' : 'Adicionar serviço'}</button>
              {svf.id > 0 && <button type="button" className="btn ghost" onClick={() => setSvf({ id: 0, name: '', device_type: 'celular', price: '', active: true })}>Cancelar edição</button>}
            </div>
          </form>
          {DEVICE_TYPES.map(dt => (
            <div key={dt} style={{ marginTop: 20 }}>
              <h3>{DEVICE_LABELS[dt]}</h3>
              <div className="table-wrap"><table>
                <thead><tr><th>Serviço</th><th>Preço</th><th>Ativo</th><th></th></tr></thead>
                <tbody>
                  {services.filter(s => s.device_type === dt).map(s => (
                    <tr key={s.id}>
                      <td>{s.name}</td>
                      <td>{brl(s.price)}</td>
                      <td>{s.active ? 'Sim' : 'Não'}</td>
                      <td>
                        <button className="btn ghost" onClick={() => setSvf({ id: s.id, name: s.name, device_type: s.device_type, price: String(s.price), active: s.active })}>Editar</button>{' '}
                        <button className="btn ghost" onClick={() => deleteService(s.id)}>Excluir</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table></div>
            </div>
          ))}
        </>
      )}

      {tab === 'clientes' && (
        <>
          <h2>{cuf.id ? 'Editar cliente' : 'Novo cliente'}</h2>
          <form onSubmit={saveCustomer} style={{ maxWidth: 'none' }}>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
              <div>
                <label>Nome</label>
                <input value={cuf.name} onChange={e => setCuf({ ...cuf, name: e.target.value })} required />
              </div>
              <div>
                <label>Telefone / WhatsApp</label>
                <input value={cuf.phone} onChange={e => setCuf({ ...cuf, phone: e.target.value })} required placeholder="(47) 99999-0000" />
              </div>
              <div>
                <label>CPF (opcional — validado)</label>
                <input value={cuf.cpf} onChange={e => setCuf({ ...cuf, cpf: e.target.value })} placeholder="000.000.000-00" />
              </div>
              <div>
                <label>E-mail</label>
                <input type="email" value={cuf.email} onChange={e => setCuf({ ...cuf, email: e.target.value })} />
              </div>
            </div>
            <label>Endereço</label>
            <input value={cuf.address} onChange={e => setCuf({ ...cuf, address: e.target.value })} />
            <div style={{ display: 'flex', gap: 8, marginTop: 12 }}>
              <button className="btn">{cuf.id ? 'Salvar alterações' : 'Cadastrar cliente'}</button>
              {cuf.id > 0 && <button type="button" className="btn ghost" onClick={() => setCuf({ id: 0, name: '', phone: '', email: '', cpf: '', address: '' })}>Cancelar edição</button>}
            </div>
          </form>
          <div className="table-wrap"><table style={{ marginTop: 16 }}>
            <thead><tr><th>Nome</th><th>Telefone</th><th>CPF</th><th>E-mail</th><th></th></tr></thead>
            <tbody>
              {customers.map(c => (
                <tr key={c.id}>
                  <td>{c.name}</td>
                  <td>{c.phone}</td>
                  <td>{c.cpf || '—'}</td>
                  <td>{c.email || '—'}</td>
                  <td><button className="btn ghost" onClick={() => setCuf({ id: c.id, name: c.name, phone: c.phone, email: c.email, cpf: c.cpf, address: c.address })}>Editar</button></td>
                </tr>
              ))}
            </tbody>
          </table></div>
          {customers.length === 0 && <p>Nenhum cliente cadastrado ainda.</p>}
        </>
      )}

      {tab === 'caixa' && (
        <>
          <h2>Caixa</h2>
          <p style={{ color: 'var(--muted)' }}>OS entregue e paga e vendas pagas entram aqui automaticamente. Lançamentos manuais são para entradas e saídas avulsas.</p>
          <div style={{ display: 'flex', gap: 8, alignItems: 'end', flexWrap: 'wrap', marginBottom: 16 }}>
            <div>
              <label>Data</label>
              <input type="date" value={cashDate} onChange={e => { setCashDate(e.target.value); }} />
            </div>
            <button className="btn ghost" onClick={async () => {
              const r = await fetch(`/api/admin/cash/summary?date_from=${cashDate}&date_to=${cashDate}`, { headers: authHeaders() })
              if (r.ok) setCashSummary(await r.json())
            }}>Ver fechamento do dia</button>
          </div>
          {cashSummary && (
            <>
              <div className="admin-grid">
                <div className="stat"><b>{brl(cashSummary.entradas)}</b>Entradas</div>
                <div className="stat"><b>{brl(cashSummary.saidas)}</b>Saídas</div>
                <div className="stat"><b>{brl(cashSummary.saldo)}</b>Saldo do dia</div>
                <div className="stat"><b>{cashSummary.os_pagas}</b>OS pagas no dia</div>
                <div className="stat"><b>{brl(cashSummary.ticket_medio_os)}</b>Ticket médio (OS)</div>
              </div>
              <p>Por método: {Object.entries(cashSummary.by_method).map(([m, v]) => `${m}: ${brl(v)}`).join(' · ') || 'Sem movimento.'}</p>
            </>
          )}
          <h3>Lançamento manual</h3>
          <form onSubmit={createCashEntry} style={{ maxWidth: 'none' }}>
            <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
              <div style={{ flex: 1, minWidth: 140 }}>
                <label>Tipo</label>
                <select value={cashf.kind} onChange={e => setCashf({ ...cashf, kind: e.target.value })}>
                  <option value="entrada">Entrada</option>
                  <option value="saida">Saída</option>
                </select>
              </div>
              <div style={{ flex: 1, minWidth: 140 }}>
                <label>Valor (R$)</label>
                <input type="number" step="0.01" value={cashf.amount} onChange={e => setCashf({ ...cashf, amount: e.target.value })} required />
              </div>
              <div style={{ flex: 1, minWidth: 140 }}>
                <label>Método</label>
                <select value={cashf.method} onChange={e => setCashf({ ...cashf, method: e.target.value })}>
                  <option value="dinheiro">Dinheiro</option>
                  <option value="pix">Pix</option>
                  <option value="cartao_debito">Cartão débito</option>
                  <option value="cartao_credito">Cartão crédito</option>
                  <option value="mercado_pago">Mercado Pago</option>
                </select>
              </div>
              <div style={{ flex: 2, minWidth: 200 }}>
                <label>Descrição</label>
                <input value={cashf.description} onChange={e => setCashf({ ...cashf, description: e.target.value })} placeholder="Ex.: compra de material de limpeza" />
              </div>
            </div>
            <button className="btn" style={{ marginTop: 12 }}>Lançar no caixa</button>
          </form>
          <h3 style={{ marginTop: 24 }}>Lançamentos</h3>
          <div className="table-wrap"><table>
            <thead><tr><th>Data</th><th>Tipo</th><th>Origem</th><th>Descrição</th><th>Método</th><th>Valor</th></tr></thead>
            <tbody>
              {cash.map(e => (
                <tr key={e.id}>
                  <td>{e.created_at?.slice(0, 16).replace('T', ' ')}</td>
                  <td>{e.kind === 'entrada' ? '⬆️ Entrada' : '⬇️ Saída'}</td>
                  <td>{e.origin === 'os' ? `OS #${e.origin_id}` : e.origin === 'venda' ? `Venda #${e.origin_id}` : 'Manual'}</td>
                  <td>{e.description}</td>
                  <td>{e.method}</td>
                  <td>{brl(e.amount)}</td>
                </tr>
              ))}
            </tbody>
          </table></div>
          {cash.length === 0 && <p>Nenhum lançamento no caixa ainda.</p>}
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
          <div className="table-wrap"><table style={{ marginTop: 16 }}>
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
          </table></div>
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

      {tab === 'usuarios' && (
        <>
          <h2>Usuários da loja</h2>
          <p style={{ color: 'var(--muted)' }}>
            Não existe auto-cadastro: só um administrador cria usuários por aqui.
            O usuário <b>admin</b> inicial não pode ser desativado nem excluído.
          </p>
          <form onSubmit={saveUser} style={{ maxWidth: 'none' }}>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
              <div>
                <label>Usuário (login){uf.id === 0 && ' *'}</label>
                <input value={uf.username} onChange={e => setUf({ ...uf, username: e.target.value })} disabled={uf.id > 0} placeholder="ex.: anderson" />
              </div>
              <div>
                <label>Nome</label>
                <input value={uf.name} onChange={e => setUf({ ...uf, name: e.target.value })} placeholder="Nome da pessoa" />
              </div>
              <div>
                <label>E-mail (opcional)</label>
                <input type="email" value={uf.email} onChange={e => setUf({ ...uf, email: e.target.value })} />
              </div>
              <div>
                <label>{uf.id > 0 ? 'Nova senha (deixe em branco para manter)' : 'Senha (mín. 8 caracteres) *'}</label>
                <input type="password" value={uf.password} onChange={e => setUf({ ...uf, password: e.target.value })} autoComplete="new-password" />
              </div>
              <div>
                <label>
                  <input type="checkbox" checked={uf.is_admin} onChange={e => setUf({ ...uf, is_admin: e.target.checked })} style={{ width: 'auto' }} /> Administrador (pode gerenciar usuários e a loja)
                </label>
              </div>
            </div>
            <button className="btn" style={{ marginTop: 16 }}>{uf.id > 0 ? 'Salvar alterações' : 'Criar usuário'}</button>
            {uf.id > 0 && <button type="button" className="btn ghost" style={{ marginLeft: 8 }} onClick={() => setUf({ id: 0, username: '', name: '', email: '', password: '', is_admin: false })}>Cancelar edição</button>}
          </form>
          <div className="table-wrap"><table style={{ marginTop: 16 }}>
            <thead><tr><th>Usuário</th><th>Nome</th><th>E-mail</th><th>Admin</th><th>Status</th><th>Ações</th></tr></thead>
            <tbody>
              {users.map(u => (
                <tr key={u.id}>
                  <td>{u.username}</td>
                  <td>{u.name}</td>
                  <td>{u.email || '—'}</td>
                  <td>{u.is_admin ? 'Sim' : 'Não'}</td>
                  <td>{u.active ? 'Ativo' : 'Desativado'}</td>
                  <td>
                    <button className="btn ghost" onClick={() => setUf({ id: u.id, username: u.username, name: u.name, email: u.email, password: '', is_admin: u.is_admin })}>Editar</button>{' '}
                    {u.username !== 'admin' && (
                      <>
                        <button className="btn ghost" onClick={() => toggleUserActive(u)}>{u.active ? 'Desativar' : 'Ativar'}</button>{' '}
                        <button className="btn ghost" onClick={() => deleteUser(u)}>Excluir</button>
                      </>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </>
      )}

      {tab === 'loja' && (
        <>
          <h2>Dados da loja</h2>
          <p style={{ color: 'var(--muted)' }}>
            Estes dados aparecem no site (rodapé, contatos, WhatsApp), no pedido de orçamento e na impressão da OS. Altere aqui e o site passa a usar os novos dados.
          </p>
          <form onSubmit={saveStore} style={{ maxWidth: 'none' }}>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
              <div>
                <label>Nome da loja</label>
                <input value={storef.name} onChange={e => setStoref({ ...storef, name: e.target.value })} />
              </div>
              <div>
                <label>WhatsApp — número (só dígitos, com DDI+DDD)</label>
                <input value={storef.whatsapp_number} onChange={e => setStoref({ ...storef, whatsapp_number: e.target.value })} placeholder="5547991794545" />
              </div>
              <div>
                <label>WhatsApp — como aparece no site</label>
                <input value={storef.whatsapp_display} onChange={e => setStoref({ ...storef, whatsapp_display: e.target.value })} placeholder="(47) 99179-4545" />
              </div>
              <div>
                <label>E-mail</label>
                <input type="email" value={storef.email} onChange={e => setStoref({ ...storef, email: e.target.value })} />
              </div>
              <div>
                <label>Endereço</label>
                <input value={storef.address} onChange={e => setStoref({ ...storef, address: e.target.value })} />
              </div>
              <div>
                <label>CEP</label>
                <input value={storef.cep} onChange={e => setStoref({ ...storef, cep: e.target.value })} />
              </div>
              <div>
                <label>Ponto de referência</label>
                <input value={storef.reference} onChange={e => setStoref({ ...storef, reference: e.target.value })} />
              </div>
              <div>
                <label>Horário de funcionamento</label>
                <input value={storef.hours} onChange={e => setStoref({ ...storef, hours: e.target.value })} />
              </div>
              <div>
                <label>Instagram</label>
                <input value={storef.instagram} onChange={e => setStoref({ ...storef, instagram: e.target.value })} placeholder="@oliveirabqx" />
              </div>
              <div>
                <label>Link do Instagram</label>
                <input value={storef.instagram_url} onChange={e => setStoref({ ...storef, instagram_url: e.target.value })} />
              </div>
              <div>
                <label>Link do Facebook</label>
                <input value={storef.facebook_url} onChange={e => setStoref({ ...storef, facebook_url: e.target.value })} />
              </div>
              <div>
                <label>CNPJ (opcional)</label>
                <input value={storef.cnpj} onChange={e => setStoref({ ...storef, cnpj: e.target.value })} />
              </div>
              <div>
                <label>Desde quando</label>
                <input value={storef.since} onChange={e => setStoref({ ...storef, since: e.target.value })} placeholder="Desde 2012" />
              </div>
              <div>
                <label>Mensagem de boas-vindas (opcional)</label>
                <input value={storef.welcome_message} onChange={e => setStoref({ ...storef, welcome_message: e.target.value })} />
              </div>
            </div>
            <button className="btn" style={{ marginTop: 16 }}>Salvar dados da loja</button>
          </form>
          {store && <p style={{ color: 'var(--muted)' }}>Em uso no site: {store.name} · WhatsApp {store.whatsapp_display} · {store.address} · {store.hours}.</p>}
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

          <h2 style={{ marginTop: 28 }}>Impressora térmica</h2>
          <p style={{ color: 'var(--muted)' }}>
            A impressão da OS acontece pelo navegador (layout 80mm, 2 vias). A impressão direta
            ESC/POS exige o QZ Tray no PC da loja — ver docs/impressora-termica.md.
          </p>
          <form onSubmit={savePrinter} style={{ maxWidth: 'none' }}>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
              <div>
                <label>Nome da impressora</label>
                <input value={printf.name} onChange={e => setPrintf({ ...printf, name: e.target.value })} placeholder="Ex.: Elgin i9" />
              </div>
              <div>
                <label>Largura do papel (mm)</label>
                <input type="number" value={printf.width_mm} onChange={e => setPrintf({ ...printf, width_mm: parseInt(e.target.value || '80', 10) })} />
              </div>
              <div>
                <label>Vias (cliente + assistência)</label>
                <input type="number" min={1} max={3} value={printf.copies} onChange={e => setPrintf({ ...printf, copies: parseInt(e.target.value || '2', 10) })} />
              </div>
              <div>
                <label>
                  <input type="checkbox" checked={printf.auto_print} onChange={e => setPrintf({ ...printf, auto_print: e.target.checked })} style={{ width: 'auto' }} /> Imprimir automaticamente ao criar a OS
                </label>
              </div>
              <div>
                <label>QZ Tray — host (impressão direta, opcional)</label>
                <input value={printf.qz_host} onChange={e => setPrintf({ ...printf, qz_host: e.target.value })} placeholder="localhost" />
              </div>
              <div>
                <label>QZ Tray — porta</label>
                <input type="number" value={printf.qz_port} onChange={e => setPrintf({ ...printf, qz_port: parseInt(e.target.value || '8181', 10) })} />
              </div>
            </div>
            <button className="btn" style={{ marginTop: 16 }}>Salvar impressora</button>
          </form>
          {printer && <p style={{ color: 'var(--muted)' }}>Configuração atual: {printer.name} · {printer.width_mm}mm · {printer.copies} vias · impressão automática {printer.auto_print ? 'ligada' : 'desligada'}.</p>}
        </>
      )}
    </section>
    </div>
  )
}
