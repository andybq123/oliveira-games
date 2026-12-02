import { waLink } from '../api'

export default function Assistencia() {
  return (
    <section className="container">
      <h1>Assistência técnica</h1>
      <p style={{ color: 'var(--muted)' }}>Assistência própria para celular, console e computador, com orçamento imediato. Traga o aparelho na loja ou chame no WhatsApp: a loja fotografa o aparelho, registra seus dados e o problema, e você recebe um número de protocolo para acompanhar o reparo.</p>
      <div className="grid">
        <div className="card"><h3>📱 Celular</h3><p style={{ color: 'var(--muted)' }}>Tela, bateria, conector, placa, transferência de dados e reparos Samsung.</p></div>
        <div className="card"><h3>🎮 Console</h3><p style={{ color: 'var(--muted)' }}>PS4, PS5, Xbox, Switch e clássicos. Garantia de 3 meses em consoles e controles.</p></div>
        <div className="card"><h3>💻 Computador</h3><p style={{ color: 'var(--muted)' }}>PC gamer e notebooks: upgrade, limpeza, formatação e reparo.</p></div>
      </div>
      <h2 style={{ marginTop: 28 }}>Como funciona</h2>
      <ol style={{ color: 'var(--muted)', lineHeight: 1.8 }}>
        <li>Você traz o aparelho na loja ou chama no WhatsApp (47) 99179-4545.</li>
        <li>A loja registra o aparelho, fotografa e abre a ordem de serviço.</li>
        <li>Você recebe o protocolo (ex.: OG-2026-0001) no WhatsApp.</li>
        <li>Acompanhe o status em <strong>Acompanhar OS</strong> com o protocolo.</li>
        <li>Quando estiver pronto, você recebe um aviso no WhatsApp e pode retirar.</li>
      </ol>
      <a className="btn" href={waLink('Olá! Preciso de assistência técnica. Meu aparelho é: ')} target="_blank" rel="noreferrer">Abrir OS pelo WhatsApp</a>
    </section>
  )
}
