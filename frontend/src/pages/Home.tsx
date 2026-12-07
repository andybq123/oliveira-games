import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { STORE, brl, fetchCategories, fetchProducts, useStoreSettings, waLinkFor, type Category, type Product } from '../api'

export default function Home() {
  const store = useStoreSettings()
  const [products, setProducts] = useState<Product[]>([])
  const [categories, setCategories] = useState<Category[]>([])
  const [cat, setCat] = useState('')
  const [sub, setSub] = useState('')
  const [search, setSearch] = useState('')
  const [error, setError] = useState('')
  const [protocol, setProtocol] = useState('')
  const navigate = useNavigate()

  useEffect(() => { fetchCategories().then(setCategories) }, [])
  useEffect(() => {
    fetchProducts({ ...(cat ? { category: cat } : {}), ...(sub ? { subcategory: sub } : {}), ...(search ? { search } : {}) })
      .then(setProducts).catch(() => setError('Não foi possível carregar os produtos. Tente novamente.'))
  }, [cat, sub, search])

  const activeCat = categories.find(c => c.slug === cat)
  const subs = activeCat ? activeCat.children : []

  return (
    <>
      <div className="hero">
        <div className="container hero-grid">
          <div>
            <span className="eyebrow">● Brusque/SC · {store.since}</span>
            <h1>Games, celulares e <span>assistência técnica</span> de confiança</h1>
            <p>Consoles, jogos, PCs gamer e celulares novos e seminovos — com assistência própria para celular, console e computador, orçamento imediato e garantia da loja.</p>
            <div className="hero-actions">
              <a className="btn" href="#produtos">Ver produtos</a>
              <Link className="btn ghost" to="/assistencia">Preciso de um reparo</Link>
            </div>
            <div className="stats-row">
              <div><b>+12</b><span>anos de loja</span></div>
              <div><b>3</b><span>tipos de aparelho</span></div>
              <div><b>1 ano</b><span>de garantia*</span></div>
            </div>
          </div>
          <div className="hero-panel">
            <h3>Acompanhe seu reparo</h3>
            <p className="muted" style={{ margin: 0 }}>Digite o protocolo que você recebeu no WhatsApp.</p>
            <form className="os-form" onSubmit={e => { e.preventDefault(); if (protocol.trim()) navigate(`/acompanhar?protocolo=${encodeURIComponent(protocol.trim())}`) }}>
              <input placeholder="Ex.: OG-2026-0001" value={protocol} onChange={e => setProtocol(e.target.value)} aria-label="Protocolo da OS" />
              <button className="btn yellow">Consultar OS</button>
              <small>Seu telefone nunca aparece na consulta.</small>
            </form>
          </div>
        </div>
      </div>

      <section id="produtos">
        <div className="container">
          <span className="eyebrow">Catálogo</span>
          <h2>Produtos da loja</h2>
          <p className="sub">Preços com “Consultar” são confirmados no WhatsApp. Celulares seminovos a partir de R$ 349,99 e novos lacrados a partir de R$ 499,99.</p>
          <div className="filters" role="tablist" aria-label="Categorias">
            <button className={cat === '' ? 'active' : ''} onClick={() => { setCat(''); setSub('') }}>Todos</button>
            {categories.map(c => (
              <button key={c.slug} className={cat === c.slug ? 'active' : ''} onClick={() => { setCat(c.slug); setSub('') }}>{c.name}</button>
            ))}
            <input placeholder="Buscar produto…" value={search} onChange={e => setSearch(e.target.value)} style={{ maxWidth: 220 }} aria-label="Buscar produto" />
          </div>
          {subs.length > 0 && (
            <div className="filters subchips" aria-label="Subcategorias">
              <button className={sub === '' ? 'active' : ''} onClick={() => setSub('')}>Todas em {activeCat?.name}</button>
              {subs.map(s => (
                <button key={s.slug} className={sub === s.slug ? 'active' : ''} onClick={() => setSub(s.slug)}>{s.name}</button>
              ))}
            </div>
          )}
          {error && <p className="error">{error}</p>}
          <div className="grid">
            {products.map(p => (
              <article className="card" key={p.id}>
                {p.image_url ? <img src={p.image_url} alt={p.name} className="card-img" /> : null}
                <span className={`tag ${p.status === 'out_of_stock' ? 'out' : 'ok'}`}>
                  {p.status === 'out_of_stock' ? 'Sem estoque — consulte' : 'Disponível'}
                </span>
                <h3>{p.name}</h3>
                <p style={{ color: 'var(--muted)', margin: 0, fontSize: '.9rem' }}>{p.description}</p>
                {p.warranty_months && <small>Garantia: {p.warranty_months} {p.warranty_months === 1 ? 'mês' : 'meses'}</small>}
                <div>
                  {p.old_price && <span className="old">{brl(p.old_price)}</span>}
                  <span className="price">{brl(p.price)}</span>
                </div>
                <Link className="btn" to={`/produto/${p.slug}`}>Ver detalhes</Link>
              </article>
            ))}
          </div>
          {products.length === 0 && !error && <p>Nenhum produto encontrado nesta categoria.</p>}
        </div>
      </section>

      <section className="alt">
        <div className="container">
          <span className="eyebrow">Assistência técnica</span>
          <h2>Conserto com orçamento imediato e garantia</h2>
          <p className="sub">A ordem de serviço é aberta pela loja: você recebe o protocolo no WhatsApp e acompanha cada etapa do reparo pelo site.</p>
          <div className="grid">
            <div className="card service-card"><div className="icon">📱</div><h3>Celular</h3><p className="muted">Troca de tela, bateria, conector de carga, placa e transferência de dados.</p></div>
            <div className="card service-card"><div className="icon">🎮</div><h3>Console</h3><p className="muted">PS4, PS5, Xbox, Switch e clássicos. Garantia de 3 meses em consoles e controles.</p></div>
            <div className="card service-card"><div className="icon">💻</div><h3>Computador</h3><p className="muted">PC gamer e notebooks: upgrade, limpeza com pasta térmica, formatação e reparo.</p></div>
          </div>
          <h2 style={{ marginTop: 40 }}>Como funciona</h2>
          <div className="steps">
            <div className="step"><h4>Traga o aparelho</h4><p>Fazemos o checklist de entrada na hora.</p></div>
            <div className="step"><h4>Receba o orçamento</h4><p>Você aprova antes de qualquer serviço.</p></div>
            <div className="step"><h4>Acompanhe online</h4><p>Cada etapa aparece na consulta da OS.</p></div>
            <div className="step"><h4>Retire com garantia</h4><p>Avisamos no WhatsApp quando ficar pronto.</p></div>
          </div>
          <p style={{ marginTop: 24, display: 'flex', gap: 10, flexWrap: 'wrap' }}><Link className="btn" to="/assistencia">Solicitar orçamento</Link>
          <Link className="btn ghost" to="/acompanhar">Acompanhar minha OS</Link></p>
        </div>
      </section>

      <section>
        <div className="container">
          <div className="cta">
            <div>
              <h2>Visite a loja ou chame no WhatsApp</h2>
              <p>{store.address} — {store.cep}{store.reference ? ` (${store.reference})` : ''} · {store.hours}</p>
            </div>
            <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
              <a className="btn" href={waLinkFor(store.whatsapp_number, 'Olá! Quero falar com a Oliveira Games.')} target="_blank" rel="noreferrer">Chamar no WhatsApp</a>
              <a className="btn" href={`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(store.address)}`} target="_blank" rel="noreferrer">Ver no mapa</a>
            </div>
          </div>
          <p className="muted" style={{ marginTop: 18, fontSize: '.85rem' }}>Trabalhamos com Microsoft · Samsung · Apple · Xiaomi · Sony. *Garantia conforme o produto ou serviço.</p>
        </div>
      </section>
    </>
  )
}
