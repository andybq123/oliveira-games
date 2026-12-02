import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { LOGO_URL, STORE, brl, fetchCategories, fetchProducts, waLink, type Category, type Product } from '../api'

const OS_STEPS = ['Recebido', 'Em análise', 'Em reparo', 'Pronto para retirada', 'Entregue']

export default function Home() {
  const [products, setProducts] = useState<Product[]>([])
  const [categories, setCategories] = useState<Category[]>([])
  const [cat, setCat] = useState('')
  const [sub, setSub] = useState('')
  const [search, setSearch] = useState('')
  const [error, setError] = useState('')
  const [proto, setProto] = useState('')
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
        <div className="container">
          <img src={LOGO_URL} alt="Oliveira Games e Telefonia" className="hero-logo" />
          <h1>Games, celulares e <span>assistência técnica</span> em Brusque/SC</h1>
          <p>Consoles, jogos, PCs gamer e celulares novos e seminovos, com assistência técnica própria, orçamento imediato e garantia da loja. {STORE.since} atendendo Brusque e região.</p>
          <div className="badges">
            <span className="badge">🎮 Consoles e jogos</span>
            <span className="badge">📱 Celulares novos e seminovos</span>
            <span className="badge">🔧 Assistência técnica própria</span>
            <span className="badge">✅ Garantia de até 1 ano</span>
          </div>
          <a className="btn yellow" href="#produtos">Ver produtos</a>{' '}
          <Link className="btn ghost" to="/assistencia">Preciso de um reparo</Link>
        </div>
      </div>

      <section className="os-tracker-section">
        <div className="container">
          <div className="os-card">
            <div>
              <h2>🔎 Acompanhe seu reparo</h2>
              <p>Deixou um aparelho na assistência? Digite o número do protocolo e veja o status em tempo real — sem precisar ligar ou ir até a loja.</p>
              <div className="os-steps">
                {OS_STEPS.map((s, i) => (
                  <span key={s} className="os-step">{i + 1}. {s}{i < OS_STEPS.length - 1 ? ' →' : ''}</span>
                ))}
              </div>
            </div>
            <form className="os-form" onSubmit={e => { e.preventDefault(); if (proto.trim()) navigate(`/acompanhar?protocolo=${encodeURIComponent(proto.trim().toUpperCase())}`) }}>
              <label htmlFor="os-proto">Número do protocolo</label>
              <input id="os-proto" value={proto} onChange={e => setProto(e.target.value)} placeholder="Ex.: OG-2026-0001" />
              <button className="btn yellow" type="submit">Consultar status</button>
              <small>Você recebeu o protocolo no WhatsApp ao abrir a OS.</small>
            </form>
          </div>
        </div>
      </section>

      <section id="produtos">
        <div className="container">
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

      <section style={{ background: 'var(--dark2)' }}>
        <div className="container">
          <h2>Sobre a loja</h2>
          <p className="sub">A Oliveira Games e Telefonia atua em Brusque/SC {STORE.since.toLowerCase()}, com loja física, venda de consoles, jogos, PCs gamer e celulares, e assistência técnica própria para celular, console e computador.</p>
          <h2>Assistência técnica</h2>
          <p className="sub">Orçamento imediato, reparos Samsung e transferência de dados. Ao abrir a OS você recebe um protocolo e acompanha o reparo pelo site.</p>
          <div className="grid">
            <div className="card"><h3>📱 Celular</h3><p style={{ color: 'var(--muted)' }}>Troca de tela, bateria, conector de carga, placa e mais. Orçamento imediato.</p></div>
            <div className="card"><h3>🎮 Console</h3><p style={{ color: 'var(--muted)' }}>PS4, PS5, Xbox, Switch e clássicos. Garantia de 3 meses em consoles e controles.</p></div>
            <div className="card"><h3>💻 Computador</h3><p style={{ color: 'var(--muted)' }}>PC gamer e notebooks: upgrade, limpeza, formatação e reparo.</p></div>
          </div>
          <p style={{ marginTop: 16 }}><Link className="btn" to="/assistencia">Abrir uma ordem de serviço</Link>{' '}
          <Link className="btn ghost" to="/acompanhar">Acompanhar minha OS</Link></p>
        </div>
      </section>

      <section>
        <div className="container">
          <h2>Marcas com que trabalhamos</h2>
          <p className="sub">Microsoft · Samsung · Apple · Xiaomi · Sony</p>
          <h2>Onde estamos</h2>
          <p>{STORE.address} — {STORE.cep} ({STORE.reference}).</p>
          <p>{STORE.hours}</p>
          <a className="btn" href={waLink('Olá! Quero falar com a Oliveira Games.')} target="_blank" rel="noreferrer">Chamar no WhatsApp</a>{' '}
          <a className="btn ghost" href="https://www.google.com/maps/search/?api=1&query=Travessa+Guilherme+Krieger+J%C3%BAnior+20+Brusque+SC" target="_blank" rel="noreferrer">Ver no mapa</a>
        </div>
      </section>
    </>
  )
}
