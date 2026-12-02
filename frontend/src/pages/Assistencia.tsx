import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useStoreSettings, waLinkFor } from '../api'

/**
 * Assistência pública (v3): o cliente NÃO abre OS por aqui.
 * São exatamente 2 ações: Solicitar orçamento e Consultar OS.
 * O formulário abaixo é um pedido de orçamento (não abre OS): a loja
 * avalia e, se o cliente trouxer o aparelho, abre a OS e envia o protocolo.
 */
export default function Assistencia() {
  const store = useStoreSettings()
  const [form, setForm] = useState({ name: '', phone: '', device_type: 'celular', brand: '', model: '', problem: '' })
  const [sent, setSent] = useState(false)
  const [error, setError] = useState('')

  const submitBudget = async (e: React.FormEvent) => {
    e.preventDefault(); setError('')
    const r = await fetch('/api/budget-requests', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(form),
    })
    if (!r.ok) { setError('Informe nome e telefone/WhatsApp para pedir o orçamento.'); return }
    setSent(true)
  }

  return (
    <section className="container">
      <h1>Assistência técnica</h1>
      <p style={{ color: 'var(--muted)' }}>Assistência própria para celular, console e computador, com orçamento imediato. Traga o aparelho na loja ou chame no WhatsApp: a loja fotografa o aparelho, registra seus dados e o problema, e você recebe um número de protocolo para acompanhar o reparo.</p>
      <div className="grid">
        <div className="card"><h3>📱 Celular</h3><p style={{ color: 'var(--muted)' }}>Tela, bateria, conector, placa, transferência de dados e reparos Samsung.</p></div>
        <div className="card"><h3>🎮 Console</h3><p style={{ color: 'var(--muted)' }}>PS4, PS5, Xbox, Switch e clássicos. Garantia de 3 meses em consoles e controles.</p></div>
        <div className="card"><h3>💻 Computador</h3><p style={{ color: 'var(--muted)' }}>PC gamer e notebooks: upgrade, limpeza, formatação e reparo.</p></div>
      </div>

      <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', marginTop: 28 }}>
        <a className="btn yellow" href={waLinkFor(store.whatsapp_number, 'Olá! Quero solicitar um orçamento de reparo. Meu aparelho é: ')} target="_blank" rel="noreferrer">💬 Solicitar orçamento</a>
        <Link className="btn" to="/acompanhar">🔎 Consultar OS</Link>
      </div>
      <p style={{ color: 'var(--muted)', marginTop: 12 }}>
        A ordem de serviço é aberta pela loja. Você recebe o protocolo (ex.: OG-2026-0001) no WhatsApp e acompanha o reparo em <strong>Consultar OS</strong>.
      </p>

      <h2 style={{ marginTop: 28 }}>Como funciona</h2>
      <ol style={{ color: 'var(--muted)', lineHeight: 1.8 }}>
        <li>Você pede o orçamento aqui ou chama no WhatsApp {store.whatsapp_display}.</li>
        <li>Traz o aparelho na loja: a equipe registra, fotografa e abre a ordem de serviço.</li>
        <li>Você recebe o protocolo (ex.: OG-2026-0001) no WhatsApp.</li>
        <li>Acompanhe o status em <strong>Consultar OS</strong> com o protocolo.</li>
        <li>Quando estiver pronto, você recebe um aviso no WhatsApp e pode retirar.</li>
      </ol>

      <h2 style={{ marginTop: 28 }}>Pedir orçamento pelo site</h2>
      <p style={{ color: 'var(--muted)' }}>Deixe seus dados e a loja retorna no seu WhatsApp. Isto é um pedido de orçamento — não abre ordem de serviço.</p>
      {sent ? (
        <p className="ok-msg">✅ Pedido de orçamento registrado! A loja retorna no seu WhatsApp.</p>
      ) : (
        <form onSubmit={submitBudget}>
          <label>Seu nome</label>
          <input value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} placeholder="Ex.: Maria Silva" />
          <label>Telefone / WhatsApp</label>
          <input value={form.phone} onChange={e => setForm({ ...form, phone: e.target.value })} placeholder="(47) 99999-0000" />
          <label>Tipo de aparelho</label>
          <select value={form.device_type} onChange={e => setForm({ ...form, device_type: e.target.value })}>
            <option value="celular">Celular</option>
            <option value="console">Console / videogame</option>
            <option value="computador">Computador / notebook</option>
            <option value="outro">Outro</option>
          </select>
          <label>Marca e modelo (se souber)</label>
          <div style={{ display: 'flex', gap: 8 }}>
            <input value={form.brand} onChange={e => setForm({ ...form, brand: e.target.value })} placeholder="Marca" />
            <input value={form.model} onChange={e => setForm({ ...form, model: e.target.value })} placeholder="Modelo" />
          </div>
          <label>O que aconteceu com o aparelho?</label>
          <textarea value={form.problem} onChange={e => setForm({ ...form, problem: e.target.value })} placeholder="Ex.: tela trincada, não liga, bateria viciada..." rows={3} />
          <button className="btn" type="submit" style={{ marginTop: 16 }}>Enviar pedido de orçamento</button>
          {error && <p className="error">{error}</p>}
        </form>
      )}
    </section>
  )
}
