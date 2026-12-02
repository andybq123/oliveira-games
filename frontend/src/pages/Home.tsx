import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { CATEGORIES, brl, fetchProducts, waLink, type Product } from '../api'

export default function Home() {
  const [products, setProducts] = useState<Product[]>([])
  const [cat, setCat] = useState('')
  const [search, setSearch] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    fetchProducts({ category: cat, search }).then(setProducts).catch(() => setError('Não foi possível carregar os produtos. Tente novamente.'))
  }, [cat, search])

  return (
    <>
      <div className="hero">
        <div className="container">
          <h1>Games, celulares e <span>assistência técnica</span> em Brusque/SC</h1>
          <p>Loja de família desde 2012. Consoles, jogos, PCs gamer e celulares novos e seminovos — com assistência técnica própria e orçamento imediato.</p>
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

      <section id="produtos">
        <div className="container">
          <h2>Produtos da loja</h2>
          <p className="sub">Preços com “Consultar” são confirmados no WhatsApp. Celulares seminovos a partir de R$ 349,99 e novos lacrados a partir de R$ 499,99.</p>
          <div className="filters">
            {CATEGORIES.map(c => (
              <button key={c.id} className={cat === c.id ? 'active' : ''} onClick={() => setCat(c.id)}>{c.label}</button>
            ))}
            <input placeholder="Buscar produto…" value={search} onChange={e => setSearch(e.target.value)} style={{ maxWidth: 220 }} />
          </div>
          {error && <p className="error">{error}</p>}
          <div className="grid">
            {products.map(p => (
              <article className="card" key={p.id}>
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
          {products.length === 0 && !error && <p>Nenhum produto encontrado.</p>}
        </div>
      </section>

      <section style={{ background: 'var(--dark2)' }}>
        <div className="container">
          <h2>Assistência técnica</h2>
          <p className="sub">Assistência própria para celular, console e computador. Orçamento imediato, reparos Samsung e transferência de dados.</p>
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
          <p>Travessa Guilherme Krieger Júnior, nº 20, sala 2 – Centro I, Brusque/SC — CEP 88350-010 (próximo à Lemus Calçados).</p>
          <p>Seg–sex 08–18h · Sáb 08–15h · Dom e feriados fechado</p>
          <a className="btn" href={waLink('Olá! Quero falar com a Oliveira Games.')} target="_blank" rel="noreferrer">Chamar no WhatsApp</a>{' '}
          <a className="btn ghost" href="https://www.google.com/maps/search/?api=1&query=Travessa+Guilherme+Krieger+J%C3%BAnior+20+Brusque+SC" target="_blank" rel="noreferrer">Ver no mapa</a>
        </div>
      </section>
    </>
  )
}
