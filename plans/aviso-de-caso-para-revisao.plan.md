# Plano — Aviso por e-mail aos revisores quando um caso chega para revisão

| Campo | Valor |
| ----- | ----- |
| Slug  | `aviso-de-caso-para-revisao` |
| Spec  | [`specs/aviso-de-caso-para-revisao.spec.md`](../specs/aviso-de-caso-para-revisao.spec.md) |

## 1. Estratégia

Reaproveitar tudo o que existe: o envio SMTP (`app/notificacao/email.py`), as
mensagens em YAML (`app/notificacao/mensagens.py`), a listagem de revisores
(`listar_revisores`) e o ponto onde o caso vira `AGUARDANDO_REVISAO`
(`_executar_e_avancar`). Uma mensagem nova, uma função de aviso, uma chamada.
**Sem migração, tabela, rota ou dependência nova.**

## 2. Architecture

```text
_executar_e_avancar (rotas_calculo.py)
   ├─ _gravar_snapshot_e_avancar      (já existe: grava e transiciona)
   └─ _avisar_revisores               (novo; try/except Exception, nunca propaga)
         ├─ repositório de contas → revisores ativos
         ├─ repositório de contas → e-mail do aluno do caso
         └─ enviador.enviar(...) por revisor (falha de um não para os demais)
```

## 3. Tech Stack

Nenhuma escolha nova: `smtplib` via `EnviadorDeEmail` já existente; PyYAML já
usado por `mensagens.py`. Justificativa: `RF-720` a `RF-727` se cumprem com o que
há; dependência nova seria excesso.

## 4. Project Structure — unidades de mudança

| Unidade | Arquivo | Mudança | Requisitos |
| ------- | ------- | ------- | ---------- |
| `U-720` | `persistencia/app_aluno/contas.py` | `listar_revisores_ativos()`: `listar_revisores()` filtrado por `bloqueado_em is None` em Python (poucos revisores; sem segunda consulta SQL a manter) | `RF-721` |
| `U-721` | `app/notificacao/textos/emails.yaml`, `app/notificacao/mensagens.py` | Mensagem `caso_para_revisao` com `{email}` e `{link}`; entra em `_MENSAGENS_ESPERADAS`; função `caso_para_revisao(email_do_aluno)` | `RF-722` |
| `U-722` | `app/http/rotas_calculo.py` | `_avisar_revisores(caso_id, ...)` e chamada em `_executar_e_avancar` depois de `_gravar_snapshot_e_avancar`; `disparar_calculo` recebe por `Depends` o repositório de contas, o enviador (`obter_enviador`) e `obter_revisores_ativos` (callable, sobrescrevível nos testes) e passa a `_executar_e_avancar` um `avisar()` já montado; ausente, não avisa | `RF-720`, `RF-723`, `RF-724`, `RF-725`, `RF-726`, `RF-727` |

Não mudam: `maquina.py`, `executor.py`, `email.py`, frontend, `listar_revisores`.

## 5. Data Model — contratos

- `listar_revisores_ativos() -> tuple[Conta, ...]`.
- `caso_para_revisao(email_do_aluno: str) -> Mensagem`. Rascunho (`OQ-720`):
  - assunto: `Novo caso aguardando revisão`
  - corpo: o aluno `{email}` terminou o questionário e o plano foi calculado; acesse `{link}`; lembrar do prazo de 2 dias úteis.
- Nenhuma coluna nova.

## 6. Data Flow

1. Cálculo termina → `_gravar_snapshot_e_avancar` grava e transiciona.
2. `_avisar_revisores` roda em `run_in_threadpool` (bloqueante: banco e SMTP — `T-187`).
3. Busca o aluno pelo `caso → conta_id → email` e a lista de revisores ativos.
4. Monta a mensagem uma vez e envia a cada revisor.

## 7. State Management

Nenhum estado novo. O aviso não grava evento nem marca "avisado" (`RSK-720`
aceito); reentrada em `AGUARDANDO_REVISAO` avisa de novo (`RF-725`).

## 8. Error Handling

- `_avisar_revisores` captura `Exception` no nível de fora (mesma decisão e mesma
  justificativa de `_avisar_aluno` em `rotas_revisao.py`: o critério é **onde**, não
  **qual** erro) e registra no log `logging.getLogger` com `CASO_ID` e a classe do
  erro. `BaseException` propaga.
- Dentro do laço, `try/except Exception` por destinatário (`RF-724`).
- Sem revisor ativo: log informativo, sem erro (`EC-720`).

## 9. Testing Strategy

Testes novos em `tests/app_aluno/test_aviso_de_caso_para_revisao.py`, com
`EnviadorEmMemoria` e repositórios em memória:

| Teste | Critério |
| ----- | -------- |
| dois revisores ativos recebem um e-mail cada | `AC-740` |
| bloqueado e aluno não recebem | `AC-741` |
| corpo tem e-mail do aluno e URL base, não tem `CASO_ID` | `AC-742` |
| envio falha para todos: caso segue `AGUARDANDO_REVISAO` | `AC-743` |
| falha no primeiro, o segundo recebe | `AC-744` |
| `listar_revisores_ativos` levanta: caso segue, nada enviado | `AC-745` |
| segunda entrada em `AGUARDANDO_REVISAO` envia de novo | `AC-746` |
| criação de conta, consentimento e `ERRO_DE_CALCULO` não enviam | `AC-747` |
| `listar_revisores_ativos` não traz bloqueado nem aluno (`requer_banco`) | `RF-721` |
| `emails.yaml` carrega e a mensagem nova interpola | `RF-722` |

Testes existentes que podem mudar: os que montam `_executar_e_avancar` ou a rota de
cálculo sem enviador. Por isso o enviador é injetado, com valor padrão em memória
nos testes.

## 10. Risks & Trade-offs

- Aviso perdido (reinício ou SMTP fora): aceito, a fila é a fonte de verdade (`RSK-720`).
- Busca do e-mail do aluno por `caso → conta`: uma consulta a mais, uma vez por caso; sem custo relevante.
- Sem link direto ao caso: simplicidade, igual a `plano_liberado` (`A-721`).

## 11. Traceability

`RF-720`/`RF-725`/`RF-726` → `U-722` · `RF-721` → `U-720` · `RF-722` → `U-721` ·
`RF-723`/`RF-724`/`RF-727` → `U-722` (§8).
