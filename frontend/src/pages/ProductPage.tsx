import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { brl, waLink, type Product } from '../api'

export default function ProductPage() {
  const { slug } = useParams()
  const [p, setP] = useState<Product | null>(null)
  const [error, setError] = useState('')
  const [mp, setMp] = useState('')
  const [name, setName] = useState('')

  useEffect(() => {
    fetch(`/api/products/${slug}`).then(r => { if (!r.ok) throw new Error(); return r.json() })
      .then(setP).catch(() => setError('Produto não encontrado.'))
  }, [slug])

  if (error) return <section className="container"><p className="error">{error}</p><Link to="/">← Voltar à loja</Link></section>
  if (!p) return <section className="container"><p>Carregando…</p></section>

  const reserve = async () => {
    const r = await fetch('/api/orders/reserve-whatsapp', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ product_id: p.id, qty: 1, customer_name: name }) })
    const d = await r.json()
    if (r.ok) window.open(d.whatsapp_url, '_blank')
    else setError(d.detail || 'Não foi possível reservar.')
  }
  const pay = async () => {
    const r = await fetch('/api/orders/mercadopago', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ product_id: p.id, qty: 1, customer_name: name }) })
    const d = await r.json()
    if (r.ok) window.open(d.init_point, '_blank')
    else setMp(d.detail || 'Pagamento indisponível.')
  }

  return (
    <section className="container">
      <Link to="/">← Voltar à loja</Link>
      <h1 style={{ marginTop: 16 }}>{p.name}</h1>
      <p style={{ color: 'var(--muted)' }}>{p.category}{p.subcategory ? ` / ${p.subcategory}` : ''}</p>
      {p.image_url && <img src={p.image_url} alt={p.name} style={{ maxWidth: 420, width: '100%', borderRadius: 12, marginBottom: 12 }} />}
      <p style={{ color: 'var(--muted)' }}>{p.description}</p>
      <p>{p.warranty_months ? `Garantia: ${p.warranty_months} ${p.warranty_months === 1 ? 'mês' : 'meses'}` : 'Consulte a garantia com a loja.'}</p>
      <p>{p.old_price && <span className="old">{brl(p.old_price)}</span>} <span className="price" style={{ fontSize: '1.8rem' }}>{brl(p.price)}</span></p>
      {p.status === 'out_of_stock' && <p className="error">Sem estoque no momento — chame no WhatsApp para consultar previsão.</p>}
      <form onSubmit={e => e.preventDefault()}>
        <label>Seu nome (opcional)</label>
        <input value={name} onChange={e => setName(e.target.value)} placeholder="Seu nome" />
      </form>
      <div style={{ display: 'flex', gap: 10, marginTop: 16, flexWrap: 'wrap' }}>
        <button className="btn yellow" onClick={pay} disabled={!p.price || p.status === 'out_of_stock'}>Comprar com Mercado Pago</button>
        <button className="btn" onClick={reserve} disabled={p.status === 'out_of_stock'}>Reservar no WhatsApp</button>
        <a className="btn ghost" href={waLink(`Olá! Tenho interesse no produto: ${p.name}`)} target="_blank" rel="noreferrer">Perguntar no WhatsApp</a>
      </div>
      {mp && <p className="error">{mp} Você pode reservar pelo WhatsApp.</p>}
      {!p.price && <p className="sub">Preço sob consulta — fale com a loja no WhatsApp.</p>}
    </section>
  )
}
