import { Link, Route, Routes } from 'react-router-dom'
import Home from './pages/Home'
import ProductPage from './pages/ProductPage'
import Assistencia from './pages/Assistencia'
import Acompanhar from './pages/Acompanhar'
import Admin from './pages/Admin'
import { waLink } from './api'

export default function App() {
  return (
    <>
      <header>
        <nav className="nav">
          <Link to="/" className="logo">OLIVEIRA <span>GAMES</span> <b>🎮</b></Link>
          <Link to="/">Loja</Link>
          <Link to="/assistencia">Assistência</Link>
          <Link to="/acompanhar">Acompanhar OS</Link>
          <Link to="/admin">Área da loja</Link>
          <span className="spacer" />
          <a className="btn" href={waLink('Olá! Vim pelo site da Oliveira Games.')} target="_blank" rel="noreferrer">WhatsApp (47) 99179-4545</a>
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
        <div className="container">
          <p><strong>Oliveira Games e Telefonia</strong> — desde 2012, em Brusque/SC.</p>
          <p>Travessa Guilherme Krieger Júnior, nº 20, sala 2 – Centro I, Brusque/SC — CEP 88350-010 (próximo à Lemus Calçados)</p>
          <p>WhatsApp: (47) 99179-4545 · E-mail: oliveirabqx1717@gmail.com · Instagram: <a href="https://www.instagram.com/oliveirabqx/" target="_blank" rel="noreferrer">@oliveirabqx</a></p>
          <p>Horário: seg–sex 08–18h · sáb 08–15h · dom e feriados fechado</p>
        </div>
      </footer>
    </>
  )
}
