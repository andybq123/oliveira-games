import { brl } from '../api'

export interface PrintOSData {
  protocol: string; device_type: string; brand: string; model: string;
  serial_imei: string; problem: string; diagnosis: string; status: string;
  status_label: string; technician: string; checklist: Record<string, string>;
  labor_price: number; discount: number; warranty_days: number;
  warranty_until: string | null; paid: boolean; payment_method: string;
  total: number; price_estimate: number | null;
  services: { id: number; name: string; price: number }[];
  parts: { id: number; name: string; qty: number; unit_price: number; total: number }[];
  customer: { name: string; phone: string; email?: string; cpf?: string; address?: string };
  created_at: string | null;
  store: { name: string; address: string; cep: string; whatsapp: string; email: string; hours: string };
  printer: { name: string; width_mm: number; copies: number };
  history: { to_status: string; status_label: string; note: string; created_at: string | null }[];
}

const CHECKLIST_LABELS: Record<string, string> = {
  tela: 'Tela', traseira: 'Traseira', botoes: 'Botões', bateria: 'Bateria',
  acessorios: 'Acessórios entregues', observacoes: 'Observações',
}

const PAYMENT_LABELS: Record<string, string> = {
  dinheiro: 'Dinheiro', pix: 'Pix', cartao_debito: 'Cartão débito',
  cartao_credito: 'Cartão crédito', mercado_pago: 'Mercado Pago',
}

/** Impressão térmica 80mm da OS (v4).
 * O navegador imprime via window.print com CSS @media print 80mm — é a via
 * que o navegador permite sem software extra. A impressão direta ESC/POS
 * bruta exige o QZ Tray no PC da loja (ver docs/impressora-termica.md).
 * Imprime 2 vias: cliente + assistência (ou o nº configurado). */
export default function PrintSheet({ data, onClose }: { data: PrintOSData; onClose: () => void }) {
  const copies = Math.max(1, Math.min(3, data.printer.copies || 2))
  const vias = Array.from({ length: copies }, (_, i) =>
    i === 0 ? 'VIA DO CLIENTE' : i === 1 ? 'VIA DA ASSISTÊNCIA' : `VIA ${i + 1}`)
  const servicesTotal = data.services.reduce((t, s) => t + (s.price || 0), 0)
  const partsTotal = data.parts.reduce((t, p) => t + (p.total || 0), 0)

  const via = (label: string) => (
    <div className="print-via" key={label}>
      <div className="print-center print-bold">{data.store.name}</div>
      <div className="print-center">{data.store.address}</div>
      <div className="print-center">{data.store.cep}</div>
      <div className="print-center">WhatsApp {data.store.whatsapp} · {data.store.email}</div>
      <div className="print-center">{data.store.hours}</div>
      <hr />
      <div className="print-center print-bold">ORDEM DE SERVIÇO — {data.protocol}</div>
      <div className="print-center print-bold">{label}</div>
      <hr />
      <div><b>Cliente:</b> {data.customer.name}</div>
      <div><b>Telefone:</b> {data.customer.phone}</div>
      {data.customer.cpf && <div><b>CPF:</b> {data.customer.cpf}</div>}
      {data.customer.address && <div><b>Endereço:</b> {data.customer.address}</div>}
      <hr />
      <div><b>Aparelho:</b> {data.device_type} — {data.brand} {data.model}</div>
      {data.serial_imei && (
        <div><b>{data.device_type === 'celular' ? 'IMEI' : 'Nº de série'}:</b> {data.serial_imei}</div>
      )}
      <div><b>Problema:</b> {data.problem}</div>
      {data.diagnosis && <div><b>Diagnóstico:</b> {data.diagnosis}</div>}
      {data.technician && <div><b>Técnico:</b> {data.technician}</div>}
      <div><b>Status:</b> {data.status_label}</div>
      {Object.entries(data.checklist || {}).filter(([, v]) => v).length > 0 && (
        <>
          <hr />
          <div className="print-bold">Checklist de entrada</div>
          {Object.entries(data.checklist).filter(([, v]) => v).map(([k, v]) => (
            <div key={k}>{CHECKLIST_LABELS[k] || k}: {v}</div>
          ))}
        </>
      )}
      <hr />
      <div className="print-bold">Serviços e valores</div>
      {data.services.map(s => (
        <div className="print-row" key={`s${s.id}`}><span>{s.name}</span><span>{brl(s.price)}</span></div>
      ))}
      {data.parts.map(p => (
        <div className="print-row" key={`p${p.id}`}><span>{p.qty}x {p.name}</span><span>{brl(p.total)}</span></div>
      ))}
      <div className="print-row"><span>Mão de obra</span><span>{brl(data.labor_price)}</span></div>
      {data.discount > 0 && <div className="print-row"><span>Desconto</span><span>− {brl(data.discount)}</span></div>}
      <div className="print-row print-bold"><span>TOTAL</span><span>{brl(data.total)}</span></div>
      <div><b>Pagamento:</b> {data.paid ? `Pago (${PAYMENT_LABELS[data.payment_method] || data.payment_method})` : 'A pagar na retirada'}</div>
      <hr />
      <div><b>Garantia do serviço:</b> {data.warranty_days} dias
        {data.warranty_until ? ` (até ${data.warranty_until.split('-').reverse().join('/')})` : ''}</div>
      <p className="print-small">
        O cliente declara que conferiu o estado do aparelho descrito acima e autoriza o serviço.
        A garantia cobre apenas o serviço/peças descritos nesta OS. A loja não se responsabiliza
        por dados, senhas ou arquivos do aparelho — faça backup antes de deixar o aparelho.
      </p>
      <br />
      <div className="print-center">________________________________</div>
      <div className="print-center">Assinatura do cliente</div>
      <br />
      <div className="print-center">________________________________</div>
      <div className="print-center">Assinatura da loja</div>
      <div className="print-center print-small">
        {data.created_at?.slice(0, 10).split('-').reverse().join('/')} — Acompanhe em oliveiragames.com.br/acompanhar
      </div>
      <div className="print-cut">✂ — — — — — — — — — — — — — — —</div>
    </div>
  )

  return (
    <div className="print-sheet">
      <div className="print-actions">
        <button className="btn" onClick={() => window.print()}>🖨️ Imprimir OS ({copies} {copies === 1 ? 'via' : 'vias'})</button>
        <button className="btn ghost" onClick={onClose}>Fechar</button>
        <small style={{ color: 'var(--muted)' }}>
          Impressora: {data.printer.name} · {data.printer.width_mm}mm ·
          use a impressora térmica como destino na janela de impressão do navegador.
        </small>
      </div>
      {vias.map(via)}
    </div>
  )
}
