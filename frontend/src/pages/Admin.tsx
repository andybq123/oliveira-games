import { useEffect, useState } from 'react'
import { authHeaders, brl } from '../api'

const STATUSES = ['recebido', 'em_analise', 'aguardando_peca', 'em_reparo', 'pronto', 'entregue', 'cancelado']

interface OSRow { id: number; protocol: string; device_type: string; brand: string; model: string; problem: string; status: string; status_label: string; customer: { name: string; phone: string }; created_by: string; price_estimate: number | null; price_final: number | null }

export default function Admin() {
  const [token, setToken] = useState(localStorage.getItem('og_token') || '')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [tab, setTab] = useState<'os' | 'produtos'>('os')
  const [osList, setOsList] = useState<OSRow[]>([])
  const [products, setProducts] = useState<{ id: number; name: string; price: number | null; status: string; category: string }[]>([])
  const [stats, setStats] = useState<{ products: number; customers: number; os_total: number; os_pronto: number; os_abertas: number } | null>(null)
  // novo produto
  const [np, setNp] = useState({ name: '', category: 'console', price: '', description: '' })

  const load = async () => {
    const h = authHeaders()
    const [s, o, p] = await Promise.all([
      fetch('/api/admin/stats', { headers: h }),
      fetch('/api/admin/os', { headers: h }),
      fetch('/api/admin/products', { headers: h }),
    ])
    if (s.ok) setStats(await s.json())
    if (o.ok) setOsList(await o.json())
    if (p.ok) setProducts(await p.json())
  }
  useEffect(() => { if (token) load() }, [token]) // eslint-disable-line

  const login = async (e: React.FormEvent) => {
    e.preventDefault(); setError('')
    const r = await fetch('/api/admin/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, password }) })
    if (!r.ok) { setError('E-mail ou senha inválidos.'); return }
    const d = await r.json()
    localStorage.setItem('og_token', d.token)
    setToken(d.token)
  }

  const setStatus = async (id: number, status: string) => {
    const r = await fetch(`/api/admin/os/${id}`, { method: 'PATCH', headers: authHeaders(), body: JSON.stringify({ status }) })
    if (r.ok) { load(); } else setError('Falha ao atualizar a OS.')
  }

  const createProduct = async (e: React.FormEvent) => {
    e.preventDefault()
    const r = await fetch('/api/admin/products', { method: 'POST', headers: authHeaders(), body: JSON.stringify({ ...np, price: np.price ? parseFloat(np.price) : null }) })
    if (r.ok) { setNp({ name: '', category: 'console', price: '', description: '' }); load() }
    else setError('Falha ao criar produto (nome duplicado?).')
  }

  if (!token) {
    return (
      <section className="container">
        <h1>Área da loja</h1>
        <p style={{ color: 'var(--muted)' }}>Acesso restrito à equipe da Oliveira Games.</p>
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
      {stats && (
        <div className="admin-grid">
          <div className="stat"><b>{stats.os_abertas}</b>OS abertas</div>
          <div className="stat"><b>{stats.os_pronto}</b>Prontas</div>
          <div className="stat"><b>{stats.os_total}</b>OS total</div>
          <div className="stat"><b>{stats.products}</b>Produtos</div>
          <div className="stat"><b>{stats.customers}</b>Clientes</div>
        </div>
      )}
      <div className="filters">
        <button className={tab === 'os' ? 'active' : ''} onClick={() => setTab('os')}>Ordens de serviço</button>
        <button className={tab === 'produtos' ? 'active' : ''} onClick={() => setTab('produtos')}>Produtos</button>
        <button onClick={() => { localStorage.removeItem('og_token'); setToken('') }}>Sair</button>
      </div>
      {error && <p className="error">{error}</p>}
      {tab === 'os' && (
        <table>
          <thead><tr><th>Protocolo</th><th>Cliente</th><th>Aparelho</th><th>Problema</th><th>Status</th><th>Origem</th></tr></thead>
          <tbody>
            {osList.map(o => (
              <tr key={o.id}>
                <td>{o.protocol}</td>
                <td>{o.customer.name}<br /><small style={{ color: 'var(--muted)' }}>{o.customer.phone}</small></td>
                <td>{o.brand} {o.model} ({o.device_type})</td>
                <td>{o.problem}</td>
                <td>
                  <select value={o.status} onChange={e => setStatus(o.id, e.target.value)}>
                    {STATUSES.map(s => <option key={s} value={s}>{s}</option>)}
                  </select>
                  {o.status === 'pronto' && <div><small>✅ cliente avisado no WhatsApp</small></div>}
                </td>
                <td>{o.created_by}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {tab === 'os' && osList.length === 0 && <p>Nenhuma OS ainda. Novas OS chegam pela loja, pelo site ou pelo agente Muse.</p>}
      {tab === 'produtos' && (
        <>
          <form onSubmit={createProduct} style={{ display: 'flex', gap: 8, flexWrap: 'wrap', maxWidth: 'none' }}>
            <input placeholder="Nome do produto" value={np.name} onChange={e => setNp({ ...np, name: e.target.value })} required style={{ flex: 2, minWidth: 200 }} />
            <select value={np.category} onChange={e => setNp({ ...np, category: e.target.value })} style={{ width: 140 }}>
              <option value="console">Console</option><option value="celular">Celular</option><option value="pc">PC Gamer</option>
              <option value="jogo">Jogo</option><option value="acessorio">Acessório</option><option value="audio">Áudio</option>
            </select>
            <input placeholder="Preço (vazio = consultar)" value={np.price} onChange={e => setNp({ ...np, price: e.target.value })} style={{ width: 160 }} />
            <button className="btn">Adicionar produto</button>
          </form>
          <table style={{ marginTop: 16 }}>
            <thead><tr><th>Produto</th><th>Categoria</th><th>Preço</th><th>Status</th></tr></thead>
            <tbody>
              {products.map(p => (
                <tr key={p.id}><td>{p.name}</td><td>{p.category}</td><td>{brl(p.price)}</td><td>{p.status}</td></tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </section>
  )
}
