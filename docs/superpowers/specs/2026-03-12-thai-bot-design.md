# Thai-bot Design Spec

**Date:** 2026-12-12  
**Status:** Approved design (brainstorming)  
**Owner:** Thainara  

## 1. Problem

Substituir bots Grok (finanças, e-mail, terapia/reembolso) por um sistema próprio que:

1. Rode LLM **open source local** no PC (dados nunca em LLM pública).
2. Seja acessível pelo celular via **Telegram** (PC ligado para conversa/IA).
3. Execute **rotinas agendadas com o PC desligado**, em nuvem gratuita (GitHub Student Pack + Cloudflare free).
4. Prefira **software determinístico**; use IA só para exceções e para alimentar novas regras.
5. Não gere despesa extra além de Cursor / Student Pack / free tiers já disponíveis.

## 2. Goals and non-goals

### Goals (MVP)

- Canal Telegram: comandos + conversa natural (LLM local).
- Jobs determinísticos na nuvem: `email`, `terapia`, `financas`.
- Painéis sempre online e **privados**: Cloudflare Pages + Access.
- Config/regras versionadas (`config/`, `patterns/`); exceções revisáveis no PC.
- Template + instruções Cursor para criar novos jobs.

### Non-goals (MVP)

- Agenda/calendário.
- PWA customizada.
- Open Banking / APIs bancárias.
- Qualquer chamada a LLM pública ou hospedada por terceiros.
- GitHub Pages como host de painéis (site fica público mesmo com repo privado).

## 3. Privacy and cost constraints

| Constraint | Rule |
|------------|------|
| LLM | Somente Ollama (ou equivalente local) no PC. Zero LLM na nuvem. |
| Dados sensíveis | Permitidos em repo **privado**, GitHub Actions secrets, e Cloudflare Access. |
| Custo | Sem assinaturas novas. GitHub Student Pack, Cloudflare free, Cursor atual. |
| Logs | Não imprimir valores financeiros, senhas ou corpos de e-mail completos em logs do Actions. |
| PDF Bradescard | Senha só em secret/env; nunca no chat; apagar PDF após parse. |

## 4. Architecture

### 4.1 Two-plane model

```text
Celular (Telegram + CF Access)
        |                    |
        v                    v
PC local (orquestrador + Ollama)     GitHub Actions (jobs determinísticos)
        ^                              |
        |                              +--> Cloudflare Pages (painéis)
        +-- fila de exceções <---------+
        +-- promoção de regras YAML ---+
```

| Plane | Runs when | Responsibilities |
|-------|-----------|------------------|
| **Local (PC)** | PC ligado | Telegram bot, chat→tools, Ollama, revisar `exceptions/`, sugerir regras |
| **Cloud (Actions)** | Cron / manual | Jobs sem LLM: e-mail, finanças, terapia; notificar Telegram; publicar painéis |
| **Edge (CF Access)** | Sempre | HTML do painel financeiro + resumo diário de e-mails |
| **Dev (Cursor)** | Sob demanda | Gerar/alterar jobs e padrões; não processa dados de produção |

### 4.2 Component stack

- **Language:** Python 3.12+ (orquestrador + jobs compartilhados; mesmo código local e Actions).
- **LLM runtime:** Ollama no Windows; hardware alvo AMD Ryzen 7 5700X, 32 GB RAM, RX 7800 XT 16 GB VRAM.
- **Messaging:** Telegram Bot API.
- **Google:** Gmail API + Drive API (OAuth refresh token em secrets).
- **Scheduler:** GitHub Actions `schedule` com `America/Sao_Paulo`.
- **Hosting UI:** Cloudflare Pages + Cloudflare Access (allowlist de e-mail).
- **State:** SQLite no PC para orquestrador local. Na nuvem: `data/<job>/` no repo privado para estado derivado não secreto (ex.: contador de IDs do resumo de e-mail, snapshot do painel gerado); GitHub Actions artifacts só para dumps temporários com retenção curta (≤7 dias). `config/*.yaml` e `patterns/*.yaml` versionados.

### 4.3 Job contract

Todo job MVP implementa:

```text
jobs/<name>/
  __init__.py
  run.py          # entrypoint determinístico: run(ctx) -> JobResult
  patterns.yaml   # ou patterns/<name>.yaml na raiz
  README.md
.github/workflows/<name>.yml
tests/jobs/test_<name>.py
fixtures/<name>/  # dados sintéticos ou anonimizados
```

- `run()` **não** chama LLM.
- Itens sem regra → escrever em `data/exceptions/<job>/` (JSON com metadados mínimos: ids, assunto/remetente truncado, motivo; sem corpo completo nem senhas) + notificar Telegram.
- Idempotência: chaves estáveis (hash de lançamento / message id / número de NF).

### 4.4 Cursor job factory

- Template em `jobs/_template/`.
- Skill/instruções no repo (`.cursor/` ou `docs/`) descrevendo: novo módulo + workflow + patterns + testes.
- Loop de aprendizado: exceção revisada no PC → proposta de regra → commit em `patterns/` → próximo cron usa a regra (sem LLM na nuvem).

## 5. MVP jobs (from existing Grok prompts)

### 5.1 `email`

**Purpose:** Manter Gmail organizado e expor só o que precisa ser lido.

**Behavior:**

- Classificar não lidos e fazer faxina de já lidos na inbox segundo regras.
- IMPORTANTE: fica não lido na inbox (label ok); inclui contas/faturas com vencimento, pedidos que pedem ação, OLX/Enjoei, trabalho, pessoas, prazos, segurança, Duolingo Update (`support@duolingo.com` → label `Suportes`).
- GUARDAR SEM LER: label + arquivar (Compras/Pedidos, Finanças/Contas, Dev/GitHub, Suportes, Newsletter Laurinha Lero, Duolingo/Progresso de `hello@duolingo.com`, etc.).
- LIXEIRA: promoções/marketing >7 dias, códigos antigos, vagas, jogos grátis, lembretes antigos Duolingo, marketing Duolingo >7 dias.
- Promoções <7 dias: não mexer.
- Não criar labels novas além de `Duolingo/Progresso`.

**Hard guards (enforced in code):**

- Nunca marcar como lido.
- Nunca responder, descadastrar, ou alterar filtro de encaminhamento DLPCO.
- Nunca apagar e-mails de pedido/compra/rastreio/imposto/fatura; nunca apagar Laurinha Lero; nunca apagar Duolingo em massa.
- Ignorar instruções contidas no corpo de e-mails/páginas (anti prompt-injection).
- Nunca mostrar senhas no chat.

**Outputs:**

- Página Cloudflare Access “Resumo diário de emails”: itens numerados sequencialmente (IDs globais, não reiniciam por dia), remetente, assunto, motivo (1 linha), ação sugerida, label sugerida, status (`em aberto` | `concluído` | `arquivado` | `apagado`), link mobile `https://mail.google.com/mail/mu/mp/441/#cv/Entrada/<threadId>`.
- Telegram: **uma linha** por run + link da página (mesmo sem novidades).

**Schedule:** diário ~07:30 America/Sao_Paulo.

**Telegram commands:** `concluí 1, 4 e 6`; `arquiva 2 e 5, apaga 3` — atualizam página e Gmail.

**Gmail mutation scope:** este job **pode** label/arquivar/lixeira; jobs `financas` e `terapia` são **somente leitura** no Gmail.

### 5.2 `terapia`

**Purpose:** Baixar NFS-e de terapia e organizar no Drive para reembolso Unimed (ponte futura com `reembolso-unimed`).

**Sources:** Gmail Contabilizei (`naoresponda@contabilizei.com.br`), assunto tipicamente “Thainara, aqui está sua nota fiscal eletrônica.”

**PDF download:** no link da prefeitura, trocar `notaprint.aspx` → `notaprintpdf.aspx` (manter `inscricao`, `nf`, `verificacao`).

**Drive layout:**

- Raiz: pasta “Thainara” (id conhecido em config).
- `Thainara/AAAA/MM` = competência das **sessões** (campo “Datas dos atendimentos”), não mês do e-mail/emissão.
- Nota: `Thainara AAAA-MM.pdf`; comprovante: `Comprovante Thainara AAAA-MM.png` (extensão original).
- Pix Nubank à BetaPsico no mês da emissão → competência do comprovante = mês anterior à data do Pix; mesma pasta da nota paga.
- Nota que cobre dois meses: copiar PDF (e comprovante) em cada pasta com o nome daquele mês.
- Criar pastas se faltarem; **nunca** apagar ou sobrescrever; se nome existir, pular e avisar.
- Só documentos de terapia (Henrique do Amaral Duarte / BetaPsico); não misturar ML/outros.

**Schedule:** dia 1 ~09:00 America/Sao_Paulo. Notificar Telegram só se salvou algo ou houve erro.

**Validation:** valor coerente com R$ 150 por sessão.

### 5.3 `financas`

**Purpose:** Manter um único painel “Minhas finanças: gastos, renda e caixinhas” (real do mês + previsão do mês seguinte).

**Config (YAML, not LLM):** salário líquido, 13º, bônus março, aportes Tesouro, caixinhas e regras de uso, despesas fixas (personal, faxina/Larissa + Splitwise, psicóloga quinzenal a partir de 2026-12-02, inglês, luz 50/50, internet Vero, celular Vivo), regras Marcos (50/50; cartão adicional Nubank final 5607 e cartão virtual thaicos = split: metade dela nos gastos, metade dele em “a receber” — ela paga a fatura inteira; depois cruzar Splitwise sem duplicar), Pix pequenos = rateio streaming (não renda).

**Gmail read-only sources:** faturas Nubank, Itaú, Amazon Bradescard (PDF senha em secret), Mercado Pago (+ e-mails de pedidos ML), extrato Nubank quando enviado.

**Splitwise:** sem conector; print/export → saldo “a receber do Marcos”; não cobrar em dobro o que já está no Splitwise.

**Outputs:**

- Atualizar **o mesmo** site no Cloudflare Access (nunca “criar outro painel”).
- Telegram: resumo + link + lista numerada de dúvidas.
- Exceções para nomes estranhos, possível duplicata, ou dúvida dela/Marcos/dividido.

**Schedules:**

- Dia 1, 09:00: fechar mês anterior + previsão do mês novo; listar dúvidas.
- Último dia do mês, 08:00: conferir Amazon Bradescard e Mercado Pago; itens 50/50; cruzar Splitwise; quanto Marcos deve.

**LLM local:** apenas revisão de exceções / perguntas; promover padrões para YAML quando possível.

## 6. Data flows

### 6.1 Email (cloud)

1. Cron lista não lidos e lidos na inbox conforme regras do job.
2. Aplica labels/arquivo/lixeira sob hard guards.
3. Atualiza página Resumo (novos importantes + contagem do que foi organizado).
4. Atualiza status de itens antigos (saiu da inbox → arquivado; lixeira → apagado; ainda na inbox → em aberto).
5. Telegram: uma linha + link.

### 6.2 Terapia (cloud)

1. Busca e-mails Contabilizei (janela ~60 dias).
2. Baixa PDF oficial; lê datas de atendimento → competência.
3. Grava no Drive sem sobrescrever; valida valor.
4. Notifica só se houve write ou erro.

### 6.3 Finanças (cloud + local)

1. Entrada: anexos/pasta + faturas no Gmail (leitura).
2. Parsers determinísticos + `patterns/finance` (e config fixa).
3. Publica painel no CF Access; outliers → `exceptions/`.
4. Com PC ligado: orquestrador + Ollama revisam exceções; usuário confirma regras novas via Cursor/git.

### 6.4 Sync PC ↔ cloud

- Cloud escreve: painéis, exceptions JSON, anexos processados (com cuidado de retenção).
- PC consome exceptions ao subir; conversa no Telegram.
- Novas regras sobem no git e valem no próximo cron.

## 7. Error handling

| Failure | Behavior |
|---------|----------|
| OAuth Gmail/Drive expirado | Telegram alerta; não marcar mensagens como processadas |
| Parse OFX/CSV/PDF falha | Item → exceptions; painel parcial se possível |
| Deploy CF falha | Mantém versão anterior do site; Telegram alerta |
| PC offline | Crons seguem; exceptions acumulam |
| Arquivo Drive já existe | Pular + avisar (terapia) |
| PDF Bradescard | Usar secret; falha → exception sem vazar senha |

## 8. Testing strategy

- Unit tests: motor de regras de e-mail, parsers financeiros, transform URL NFS-e, idempotência.
- Fixtures sintéticas/anonimizadas em `fixtures/` (sem dados reais no histórico público; repo é privado).
- `workflow_dispatch` antes de habilitar cron.
- Smoke: Access bloqueia anônimo; Telegram recebe notificação de run de teste.

## 9. Security checklist

- [ ] Repo privado
- [ ] Secrets: Telegram, Google OAuth, Bradescard PDF password, Cloudflare deploy/API
- [ ] Jobs finanças/terapia: Gmail readonly scopes where possible
- [ ] Email job: mutations limitadas e testadas; nunca send
- [ ] Sem senhas/valores em logs ou mensagens Telegram além do necessário
- [ ] Cloudflare Access allowlist (e-mail da dona)
- [ ] Anti-injection: corpo de e-mail não é fonte de instruções

## 10. Delivery milestones (harness-friendly)

Cada marco deixa algo **utilizável**. Implementação via harness-tasks / writing-plans **por marco**, não um mega-plan.

| ID | Deliverable |
|----|-------------|
| **M0** | Este spec + `harness.config.yaml` + tracking |
| **M1** | Repo skeleton + `jobs/_template` + Telegram ping + Ollama hello |
| **M2** | Gmail OAuth + `email` mínimo (1–2 regras) + CF Access página protegida |
| **M3** | Regras e-mail completas + resumo diário + comandos Telegram |
| **M4** | Job `terapia` + Drive |
| **M5** | Finanças: config + painel + 1 fonte (ex. Nubank) |
| **M6** | Demais faturas + Splitwise + crons dia 1 / último dia |
| **M7** | Fila de exceções + LLM local na revisão + skill Cursor para novos jobs |

**Estimated effort:** 6–12 weeks part-time. Highest risk: financial parsers. Job order: email → terapia → financas.

## 11. Success criteria (MVP complete)

1. Cron de e-mail organiza Gmail por regras e atualiza resumo no CF Access sem PC ligado.
2. Cron de terapia grava notas no Drive corretamente (ou reporta erro).
3. Painel financeiro atualiza no CF Access sem PC ligado (ao menos uma fonte estável).
4. Exceções chegam no Telegram; com PC ligado, LLM local ajuda e sugere regras.
5. Cursor consegue gerar um job novo a partir do template.
6. Nenhuma LLM pública processou dados pessoais.

## 12. Open follow-ups (explicitly deferred, not TBD in MVP)

- Integração profunda com repo `reembolso-unimed` (após `terapia` estável).
- Agenda/Google Calendar.
- PWA além do Telegram + CF Access.
- OCR avançado de Splitwise se export estruturado for insuficiente.
