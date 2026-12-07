import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { waLinkFor } from '../api'

interface Budget {
  protocol: string; device_type: string; brand: string; model: string; problem: string;
  diagnosis: string; status: string; status_label: string; customer_name: string;
  services: { name: string; price: number }[];
  parts: { name: string; qty: number; total: number }[];
  labor_price: number; discount: number; total: number; warranty_days: number;
  photos: string[]; can_decide: boolean;
  store: { name: string; whatsapp_number: string };
}

const brl = (v: number) => `R$ ${(v || 0).toFixed(2).replace('.', ',')}`

export default function Orcamento() {
  const { token = '' } = useParams()
  const [b, setB] = useState<Budget | null>(null)
  const [error, setError] = useState('')
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [confirmReject, setConfirmReject] = useState(false)

  useEffect(() => {
    fetch(`/api/budget/${encodeURIComponent(token)}`)
      .then(async r => { if (!r.ok) throw new Error(); setB(await r.json()) })
      .catch(() => setError('Link de orçamento inválido ou expirado. Fale com a loja pelo WhatsApp.'))
  }, [token])

  const decide = async (approve: boolean) => {
    setBusy(true); setError('')
    try {
      const r = await fetch(`/api/budget/${encodeURIComponent(token)}/decision`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ approve, note }),
      })
      const d = await r.json().catch(() => ({}))
      if (!r.ok) { setError(d.detail || 'Não foi possível registrar sua resposta.'); return }
      setB(d); setConfirmReject(false)
    } catch { setError('Sem conexão com o servidor. Tente de novo.') } finally { setBusy(false) }
  }

  if (error && !b) return <section className="container" style={{ padding: '48px 20px' }}><h1>Orçamento</h1><p className="error">{error}</p></section>
  if (!b) return <section className="container" style={{ padding: '48px 20px' }}><p>Carregando orçamento…</p></section>

  return (
    <section className="container" style={{ padding: '32px 20px', maxWidth: 760 }}>
      <p style={{ color: 'var(--muted)', margin: 0 }}>{b.store.name} · OS {b.protocol}</p>
      <h1 style={{ marginTop: 6 }}>Orçamento do seu {b.device_type}</h1>
      <p>Olá {b.customer_name}! Confira abaixo o orçamento do reparo do <strong>{b.brand} {b.model}</strong>.</p>

      <div className="card" style={{ padding: 20 }}>
        <p style={{ margin: '0 0 6px' }}><strong>Problema informado:</strong> {b.problem}</p>
        {b.diagnosis && <p style={{ margin: '0 0 6px' }}><strong>Diagnóstico:</strong> {b.diagnosis}</p>}
        <div className="table-wrap" style={{ marginTop: 12 }}><table>
          <tbody>
            {b.services.map((s, i) => <tr key={`s${i}`}><td>{s.name}</td><td style={{ textAlign: 'right' }}>{brl(s.price)}</td></tr>)}
            {b.parts.map((p, i) => <tr key={`p${i}`}><td>{p.name}{p.qty > 1 ? ` (x${p.qty})` : ''}</td><td style={{ textAlign: 'right' }}>{brl(p.total)}</td></tr>)}
            {b.labor_price > 0 && <tr><td>Mão de obra</td><td style={{ textAlign: 'right' }}>{brl(b.labor_price)}</td></tr>}
            {b.discount > 0 && <tr><td>Desconto</td><td style={{ textAlign: 'right' }}>− {brl(b.discount)}</td></tr>}
            <tr><td><strong>Total</strong></td><td style={{ textAlign: 'right' }}><strong style={{ fontSize: '1.3rem' }}>{brl(b.total)}</strong></td></tr>
          </tbody>
        </table></div>
        <p style={{ color: 'var(--muted)', marginBottom: 0 }}>Garantia do serviço: {b.warranty_days} dias.</p>
      </div>

      {b.photos.length > 0 && (
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 16 }}>
          {b.photos.map(ph => <a key={ph} href={ph} target="_blank" rel="noreferrer"><img src={ph} alt="Foto do aparelho" style={{ width: 110, height: 110, objectFit: 'cover', borderRadius: 10, border: '1px solid var(--border)' }} /></a>)}
        </div>
      )}

      <div style={{ marginTop: 24 }}>
        {b.can_decide ? (
          <>
            <label style={{ display: 'block', marginBottom: 12 }}>Comentário (opcional)
              <textarea value={note} onChange={e => setNote(e.target.value)} maxLength={500} rows={2} placeholder="Ex.: pode fazer, retiro sexta" />
            </label>
            {!confirmReject ? (
              <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
                <button className="btn yellow" disabled={busy} onClick={() => decide(true)}>✅ Aprovar orçamento</button>
                <button className="btn ghost" disabled={busy} onClick={() => setConfirmReject(true)}>Recusar</button>
              </div>
            ) : (
              <div className="card" style={{ padding: 16 }}>
                <p style={{ marginTop: 0 }}>Tem certeza? Ao recusar, o reparo não será feito e você pode retirar o aparelho na loja.</p>
                <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
                  <button className="btn danger" disabled={busy} onClick={() => decide(false)}>Sim, recusar</button>
                  <button className="btn ghost" onClick={() => setConfirmReject(false)}>Voltar</button>
                </div>
              </div>
            )}
          </>
        ) : b.status === 'cancelado' ? (
          <p className="error">Orçamento recusado. Combine a retirada do aparelho com a loja.</p>
        ) : (
          <p className="ok-msg">✅ Orçamento respondido. Situação atual: <strong>{b.status_label}</strong>.</p>
        )}
        {error && <p className="error">{error}</p>}
        <p style={{ marginTop: 20 }}><a href={waLinkFor(b.store.whatsapp_number, `Olá! Tenho uma dúvida sobre o orçamento da OS ${b.protocol}.`)} target="_blank" rel="noreferrer">Dúvidas? Fale com a loja no WhatsApp</a></p>
      </div>
    </section>
  )
}
