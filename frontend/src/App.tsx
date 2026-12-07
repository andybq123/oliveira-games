import { useEffect, useState } from 'react'
import { Link, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import Home from './pages/Home'
import ProductPage from './pages/ProductPage'
import Assistencia from './pages/Assistencia'
import Acompanhar from './pages/Acompanhar'
import Orcamento from './pages/Orcamento'
import Admin from './pages/Admin'
import { LOGO_URL, LOGO_URL_REMOTE, STORE, applyTheme, initialTheme, useStoreSettings, waLinkFor, type Theme } from './api'

/** Logo sem fundo (PNG local). Se o arquivo local falhar, tenta a URL do Wix;
 * se essa também falhar, mostra a marca em texto — nunca uma imagem quebrada. */
export function Logo({ className }: { className?: string }) {
  const [src, setSrc] = useState(LOGO_URL)
  const [failed, setFailed] = useState(false)
  if (failed) {
    return <span className="logo"><span>OLIVEIRA</span>&nbsp;<b>GAMES</b></span>
  }
  return (
    <img
      src={src}
      alt="Oliveira Games e Telefonia"
      className={className || 'logo-img'}
      onError={() => { if (src === LOGO_URL) setSrc(LOGO_URL_REMOTE); else setFailed(true) }}
    />
  )
}

export default function App() {
  const store = useStoreSettings()
  const [theme, setTheme] = useState<Theme>(() => initialTheme())
  const [menuOpen, setMenuOpen] = useState(false)
  const location = useLocation()
  useEffect(() => { setMenuOpen(false) }, [location.pathname])
  const toggleTheme = () => {
    const next: Theme = theme === 'dark' ? 'light' : 'dark'
    setTheme(next)
    applyTheme(next)
  }
  return (
    <>
      <header>
        <nav className="nav" aria-label="Menu principal">
          <Link to="/" className="logo" aria-label="Oliveira Games — início">
            <Logo />
          </Link>
          <div className={`nav-links${menuOpen ? ' open' : ''}`}>
            <NavLink to="/" end>Loja</NavLink>
            <NavLink to="/assistencia">Assistência</NavLink>
            <NavLink to="/acompanhar">Acompanhar OS</NavLink>
            <NavLink to="/admin">Área da loja</NavLink>
          </div>
          <span className="spacer" />
          <div className="nav-actions">
            <button className="theme-toggle" onClick={toggleTheme} aria-label="Alternar tema claro e escuro">
              {theme === 'dark' ? '☀️' : '🌙'}
            </button>
            <a className="btn sm wa-btn" href={waLinkFor(store.whatsapp_number, 'Olá! Vim pelo site da Oliveira Games.')} target="_blank" rel="noreferrer">WhatsApp</a>
            <button className="menu-toggle" onClick={() => setMenuOpen(o => !o)} aria-expanded={menuOpen} aria-label="Abrir menu">☰</button>
          </div>
        </nav>
      </header>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/produto/:slug" element={<ProductPage />} />
        <Route path="/assistencia" element={<Assistencia />} />
        <Route path="/acompanhar" element={<Acompanhar />} />
        <Route path="/orcamento/:token" element={<Orcamento />} />
        <Route path="/admin" element={<Admin />} />
      </Routes>
      <footer>
        <div className="container footer-grid">
          <div>
            <Logo className="logo-img footer-logo" />
            <p>Loja de games e assistência técnica em Brusque/SC. {store.since}.</p>
          </div>
          <div>
            <h4>Loja</h4>
            <p><Link to="/">Produtos</Link></p>
            <p><Link to="/assistencia">Assistência técnica</Link></p>
            <p><Link to="/acompanhar">Acompanhar OS</Link></p>
            <p><Link to="/admin">Área da loja</Link></p>
          </div>
          <div>
            <h4>Contato</h4>
            <p>{store.address}<br />{store.cep}{store.reference ? ` — ${store.reference}` : ''}</p>
            <p>WhatsApp: {store.whatsapp_display}<br />E-mail: {store.email}<br />Instagram: <a href={store.instagram_url} target="_blank" rel="noreferrer">{store.instagram}</a></p>
          </div>
          <div>
            <h4>Horário de funcionamento</h4>
            <p>{store.hours}</p>
          </div>
        </div>
        <div className="container footer-bottom">
          <span>© {new Date().getFullYear()} {store.name} — Brusque/SC. Todos os direitos reservados.</span>
        </div>
      </footer>
    </>
  )
}
