# Impressora térmica — Oliveira Games (v4)

## O que funciona hoje (sem instalar nada)

O sistema imprime a OS pelo navegador: na Área da loja, abra a OS e clique em
**Imprimir OS**. Abre a tela de impressão em layout de **80mm** com:

- cabeçalho da loja (nome, endereço, WhatsApp, e-mail, horário)
- cliente (nome, telefone, **CPF**, endereço)
- aparelho (tipo, marca, modelo, IMEI ou nº de série), problema e diagnóstico
- checklist de entrada (tela, traseira, botões, bateria, acessórios, observações)
- serviços e peças com valores, mão de obra, desconto e **total**
- garantia em dias, termo de garantia e linhas de assinatura
- **2 vias**: VIA DO CLIENTE e VIA DA ASSISTÊNCIA (nº de vias configurável)

Na janela de impressão do navegador, escolha a impressora térmica como
destino. Dica: marque "Gráficos de segundo plano" se o cabeçalho sair sem
fundo, e ajuste as margens para "Nenhuma" para o papel de 80mm renderizar
correto.

Se **Imprimir automaticamente ao criar OS** estiver ligado nas configurações
(Área da loja → Conta → Impressora térmica), a tela de impressão abre sozinha
assim que a OS é criada.

## Impressão direta ESC/POS (avançado — opcional)

A impressão direta — o sistema mandar a OS para a impressora sem abrir a
janela do navegador — **não funciona só com o navegador**: por segurança, um
site não pode falar direto com a impressora USB/rede do PC. Para isso existe
o **QZ Tray** (https://qz.io/download/), um programa gratuito que roda no PC
da loja e recebe comandos de impressão do navegador:

1. Instale o QZ Tray no PC da loja (o mesmo PC onde a impressora térmica
   está instalada) e deixe-o rodando.
2. Na Área da loja → Conta → Impressora térmica, preencha o endereço do
   QZ Tray (padrão: `localhost`, porta `8181`).
3. Com o QZ Tray rodando, o botão "Imprimir OS" pode enviar o comprovante
   direto para a impressora térmica, sem a janela do navegador.

**Honestidade técnica:** nesta versão o sistema deixa os campos do QZ Tray
prontos e imprime pela janela do navegador (que funciona em qualquer PC, sem
instalar nada). O envio ESC/POS bruto via QZ Tray é o próximo passo e depende
do QZ Tray instalado no PC da loja — não inventamos que ele já funciona sem
o programa.

## Configurações (Área da loja → Conta → Impressora térmica)

| Campo | Padrão | Para que serve |
|---|---|---|
| Nome da impressora | Impressora térmica | Nome de exibição (ex.: Elgin i9) |
| Largura | 80mm | Largura do papel térmico |
| Imprimir automaticamente ao criar OS | Não | Abre a impressão ao criar a OS |
| Vias | 2 | Cliente + assistência |
| QZ Tray — host | localhost | Endereço do QZ Tray no PC da loja |
| QZ Tray — porta | 8181 | Porta do QZ Tray |

## Deploy

Nada aqui muda o deploy Docker: a configuração fica no banco (tabela
`printer_settings`, uma única linha) e a impressão acontece no navegador do
PC da loja, não no servidor.
