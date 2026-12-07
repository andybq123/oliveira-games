import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useStoreSettings } from '../api'

const STEPS = ['recebido', 'em_analise', 'aguardando_aprovacao', 'aprovado', 'aguardando_peca', 'em_reparo', 'pronto', 'entregue']
const LABELS: Record<string, string> = {
  recebido: 'Recebido', em_analise: 'Em análise', aguardando_aprovacao: 'Aguardando sua aprovação', aprovado: 'Orçamento aprovado', aguardando_peca: 'Aguardando peça',
  em_reparo: 'Em reparo', pronto: 'Pronto para retirada', entregue: 'Entregue', cancelado: 'Cancelado',
}

interface OSInfo { protocol: string; device_type: string; brand: string; model: string; problem: string; status: string; status_label: string; price_estimate: number | null; price_final: number | null; created_at: string; customer_name: string }

export default function Acompanhar() {
  const store = useStoreSettings()
  const [params] = useSearchParams()
  const [proto, setProto] = useState(params.get('protocolo') || '')
  const [os, setOs] = useState<OSInfo | null>(null)
  const [error, setError] = useState('')

  const lookup = async (e?: React.FormEvent) => {
    e?.preventDefault()
    setError(''); setOs(null)
    const r = await fetch(`/api/os/lookup?protocolo=${encodeURIComponent(proto.trim().toUpperCase())}`)
    if (!r.ok) { setError('Protocolo não encontrado. Confira o número (ex.: OG-2026-0001).'); return }
    setOs(await r.json())
  }

  // v6: vindo da página inicial com ?protocolo=, já consulta sozinho
  useEffect(() => { if (params.get('protocolo')) lookup() }, []) // eslint-disable-line

  const idx = os ? STEPS.indexOf(os.status) : -1
  return (
    <section className="container">
      <h1>Acompanhar ordem de serviço</h1>
      <p style={{ color: 'var(--muted)' }}>Digite o protocolo recebido no WhatsApp (ex.: OG-2026-0001).</p>
      <form onSubmit={lookup} style={{ display: 'flex', gap: 8 }}>
        <input value={proto} onChange={e => setProto(e.target.value)} placeholder="OG-2026-0001" />
        <button className="btn" type="submit">Consultar</button>
      </form>
      {error && <p className="error">{error}</p>}
      {os && (
        <div style={{ marginTop: 24 }}>
          <h2>{os.protocol} — {os.brand} {os.model} ({os.device_type})</h2>
          <p style={{ color: 'var(--muted)' }}>Problema informado: {os.problem}</p>
          <p>Status atual: <strong>{os.status_label}</strong></p>
          {os.price_estimate != null && <p>Orçamento estimado: R$ {os.price_estimate.toFixed(2).replace('.', ',')}</p>}
          {os.price_final != null && <p>Valor final: R$ {os.price_final.toFixed(2).replace('.', ',')}</p>}
          {os.status === 'cancelado' ? <p className="error">Esta OS foi cancelada. Fale com a loja para mais informações.</p> : (
            <ul className="timeline">
              {STEPS.map((s, i) => (
                <li key={s} className={i < idx ? 'done' : i === idx ? 'current' : ''}>{LABELS[s]}{i === idx ? ' ← você está aqui' : ''}</li>
              ))}
            </ul>
          )}
          {os.status === 'pronto' && <p className="ok-msg">✅ Seu aparelho está pronto! Retire na loja: {store.address}. {store.hours}.</p>}
        </div>
      )}
    </section>
  )
}
