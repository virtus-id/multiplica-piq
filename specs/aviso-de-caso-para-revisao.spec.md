# Spec — Aviso por e-mail aos revisores quando um caso chega para revisão

| Campo  | Valor |
| ------ | ----- |
| Slug   | `aviso-de-caso-para-revisao` |
| Status | `rascunho` |
| Autor  | `sdd-spec`, a partir das decisões do dono do produto |
| Data   | 2026-12-07 |
| Fonte  | Decisões do dono do produto de 2026-12-07 (`D-720` a `D-723`, abaixo) — **fechadas, não se reabrem nesta spec** |

> **Sem stack e sem implementação.** Estados, rotas e o envio de e-mail aparecem
> porque já existem e são o contrato observável; como mudar o código é trabalho
> de `plans/aviso-de-caso-para-revisao.plan.md`.

### Decisões que esta spec registra (2026-12-07)

| ID      | Decisão |
| ------- | ------- |
| `D-720` | O aviso dispara quando o caso passa a `AGUARDANDO_REVISAO`: o aluno terminou o questionário **e** o cálculo foi concluído. É o momento em que existe algo para o revisor conferir |
| `D-721` | Motivo: a equipe tem **2 dias úteis** para dar retorno ao aluno. Quanto mais cedo souber, mais cedo age |
| `D-722` | Destinatários: **todos os revisores ativos** — conta com `e_revisor = true` e `bloqueado_em` nulo. Sem lista fixa, sem preferência por revisor |
| `D-723` | Não há aviso na compra nem na criação da conta: caso vazio não é trabalho para o revisor |

---

## 1. Overview

**Problema.** Hoje o revisor só descobre que há um caso aguardando abrindo a fila.
Com prazo de 2 dias úteis para responder ao aluno, cada hora sem saber consome
prazo.

**Objetivo.** Assim que o cálculo de um caso termina e ele passa a aguardar
revisão, cada revisor ativo recebe um e-mail avisando que chegou um caso, com o
e-mail do aluno e o link do sistema. **Para quem:** a equipe de revisão.

## 2. Functional Requirements

| ID       | Requisito | Origem | Prioridade |
| -------- | --------- | ------ | ---------- |
| `RF-720` | Quando um caso passa de `CALCULANDO` para `AGUARDANDO_REVISAO`, o sistema envia **um e-mail a cada revisor ativo** | `D-720`, `D-722` | essencial |
| `RF-721` | Revisor ativo é a conta com `e_revisor = true` e `bloqueado_em` nulo. Conta de aluno, conta bloqueada e conta que deixou de ser revisora **não** recebem | `D-722` | essencial |
| `RF-722` | O e-mail traz o **e-mail do aluno** do caso e o link para a URL base do app (`URL_BASE_APP`). Não traz `CASO_ID`, valores, dívidas nem qualquer dado financeiro | `D-720`, `RF-111` (e) | essencial |
| `RF-723` | O aviso **nunca** impede nem desfaz o avanço do caso: falha ao listar revisores, de configuração ou de envio deixa o caso em `AGUARDANDO_REVISAO`, sem erro para o aluno | `D-720` | essencial |
| `RF-724` | A falha de um destinatário não impede o envio aos demais | `D-722` | essencial |
| `RF-725` | Cada entrada em `AGUARDANDO_REVISAO` gera um aviso, inclusive quando o caso volta a esse estado depois de uma reprovação e novo cálculo: é novo trabalho para o revisor | `D-721` | importante |
| `RF-726` | Não há aviso na criação da conta, na compra, no consentimento, durante a coleta nem em qualquer outra transição | `D-723` | essencial |
| `RF-727` | Falha de aviso fica registrada no log da aplicação com o motivo, sem e-mail de destinatário nem dado do aluno além do `CASO_ID` | `RF-723` | importante |

## 3. User Stories

### `US-720` — Saber na hora que chegou um caso
Como **revisor**, quero receber um e-mail quando um aluno termina o questionário
e o plano é calculado, para começar a conferência dentro do prazo de 2 dias úteis.

## 4. Acceptance Criteria

| ID       | Story    | Critério |
| -------- | -------- | -------- |
| `AC-740` | `US-720` | Dado um caso em `CALCULANDO` e dois revisores ativos, quando o cálculo termina e o caso vai a `AGUARDANDO_REVISAO`, então cada um recebe exatamente um e-mail (`RF-720`) |
| `AC-741` | `US-720` | Dados um revisor bloqueado, um revisor ativo e um aluno, quando o caso chega a `AGUARDANDO_REVISAO`, então só o revisor ativo recebe (`RF-721`) |
| `AC-742` | `US-720` | O corpo do e-mail contém o e-mail do aluno do caso e a URL base, e **não** contém o `CASO_ID` (`RF-722`) |
| `AC-743` | `US-720` | Dado que o envio falha para todos, quando o caso chega a `AGUARDANDO_REVISAO`, então o estado do caso é `AGUARDANDO_REVISAO` e o evento `snapshot_anexado` está gravado (`RF-723`) |
| `AC-744` | `US-720` | Dado que o envio ao primeiro revisor falha, então o segundo ainda recebe (`RF-724`) |
| `AC-745` | `US-720` | Dado que a busca de revisores levanta erro, então o caso fica em `AGUARDANDO_REVISAO` e nada é enviado (`RF-723`) |
| `AC-746` | `US-720` | Dado um caso reprovado que volta à coleta e é recalculado, quando chega de novo a `AGUARDANDO_REVISAO`, então os revisores recebem novo e-mail (`RF-725`) |
| `AC-747` | `US-720` | Dados a criação de conta, o consentimento, a coleta e o cálculo que falha (`ERRO_DE_CALCULO`), então nenhum e-mail é enviado a revisor (`RF-726`) |

## 5. Non-Functional Requirements

- **Tempo:** o aviso sai na mesma execução em segundo plano do cálculo, logo após a transição; não atrasa a resposta ao aluno, que já foi dada.
- **Privacidade:** o e-mail ao revisor não carrega dado financeiro nem `CASO_ID` (`RF-722`); o log não carrega e-mail de destinatário (`RF-727`).
- **Confiabilidade:** sem fila nem reenvio automático — mesmo critério de `app/notificacao/email.py` (`OQ-06`, piloto de 1 a 3 alunos). Falha fica no log (`RF-727`) e a fila de revisão continua sendo a fonte de verdade.

## 6. Edge Cases

| ID       | Situação | Comportamento |
| -------- | -------- | ------------- |
| `EC-720` | Nenhum revisor ativo | Nada é enviado; o caso avança; log informa que não havia destinatário |
| `EC-721` | Variáveis `SMTP_*` ou `URL_BASE_APP` ausentes | Aviso falha e é registrado; o caso avança (`RF-723`) |
| `EC-722` | Mesmo e-mail em duas contas de revisor | Cada conta recebe o seu; sem deduplicação (e-mail é único por conta) |
| `EC-723` | Dois casos chegam quase juntos | Dois e-mails por revisor, um por caso |
| `EC-724` | O processo reinicia entre a transição e o envio | O aviso se perde; a fila de revisão mostra o caso. Aceito (`RSK-720`) |

## 7. Assumptions

- `A-720` O envio de e-mail por SMTP já está configurado em produção (os e-mails de acesso saem hoje).
- `A-721` O revisor entra pela URL base e vê a fila; o e-mail não leva a um caso específico.
- `A-722` Os revisores ativos são poucos; enviar em sequência é suficiente.

## 8. Risks

| ID        | Risco | Mitigação |
| --------- | ----- | --------- |
| `RSK-720` | Aviso perdido por falha de envio ou reinício, e o revisor só ver o caso ao abrir a fila | Aceito. A fila continua sendo a fonte de verdade; o log registra a falha |
| `RSK-721` | E-mail marcado como spam | Mesmo remetente e provedor dos e-mails de acesso, já em uso |

## 9. Out of Scope

- Aviso ao aluno (já existe para plano liberado).
- Lembrete de prazo, escalonamento ou aviso de caso parado.
- Preferências por revisor (silenciar, só certos alunos).
- Link direto para o caso; resumo do caso no e-mail.
- Fila, reenvio automático, Slack ou outro canal.

## 10. Open Questions

| ID       | Pergunta | Estado |
| -------- | -------- | ------ |
| `OQ-720` | Redação do e-mail ao revisor (rascunho no plano §5) | `aberta` — o teste verifica presença de e-mail do aluno e URL, nunca a frase |
