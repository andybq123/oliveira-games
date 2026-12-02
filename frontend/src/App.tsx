import { Link, Route, Routes } from 'react-router-dom'
import Home from './pages/Home'
import ProductPage from './pages/ProductPage'
import Assistencia from './pages/Assistencia'
import Acompanhar from './pages/Acompanhar'
import Admin from './pages/Admin'
import { LOGO_URL, STORE, waLink } from './api'

export default function App() {
  return (
    <>
      <header>
        <nav className="nav">
          <Link to="/" className="logo" aria-label="Oliveira Games — início">
            <img src={LOGO_URL} alt="Oliveira Games e Telefonia" className="logo-img" />
          </Link>
          <Link to="/">Loja</Link>
          <Link to="/assistencia">Assistência</Link>
          <Link to="/acompanhar" className="btn yellow os-nav-btn">🔎 Acompanhar minha OS</Link>
          <Link to="/admin">Área da loja</Link>
          <span className="spacer" />
          <a className="btn" href={waLink('Olá! Vim pelo site da Oliveira Games.')} target="_blank" rel="noreferrer">WhatsApp {STORE.whatsapp}</a>
        </nav>
      </header>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/produto/:slug" element={<ProductPage />} />
        <Route path="/assistencia" element={<Assistencia />} />
        <Route path="/acompanhar" element={<Acompanhar />} />
        <Route path="/admin" element={<Admin />} />
      </Routes>
      <footer>
        <div className="container footer-grid">
          <div>
            <img src={LOGO_URL} alt="Oliveira Games e Telefonia" className="logo-img footer-logo" />
            <p>Loja de games e assistência técnica em Brusque/SC. {STORE.since}.</p>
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
            <p>{STORE.address}<br />{STORE.cep} — {STORE.reference}</p>
            <p>WhatsApp: {STORE.whatsapp}<br />E-mail: {STORE.email}<br />Instagram: <a href={STORE.instagramUrl} target="_blank" rel="noreferrer">{STORE.instagram}</a></p>
          </div>
          <div>
            <h4>Horário de funcionamento</h4>
            <p>Segunda a sexta: 08h às 18h<br />Sábado: 08h às 15h<br />Domingo e feriados: fechado</p>
          </div>
        </div>
        <div className="container footer-bottom">
          <span>© {new Date().getFullYear()} Oliveira Games e Telefonia — Brusque/SC. Todos os direitos reservados.</span>
        </div>
      </footer>
    </>
  )
}
