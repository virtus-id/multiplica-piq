# Backlog — Aviso por e-mail aos revisores quando um caso chega para revisão

| Campo | Valor |
| ----- | ----- |
| Slug  | `aviso-de-caso-para-revisao` |
| Spec  | [`specs/aviso-de-caso-para-revisao.spec.md`](../specs/aviso-de-caso-para-revisao.spec.md) |
| Plano | [`plans/aviso-de-caso-para-revisao.plan.md`](../plans/aviso-de-caso-para-revisao.plan.md) |

> Numeração conferida em `tasks/`: último `T-705` (`tasks/acesso-sem-senha.tasks.md`); este backlog usa `T-710` a `T-713`.
>
> **Ordem:** persistência (`T-710`) → mensagem (`T-711`) → aviso e gancho (`T-712`) → testes de falha e fechamento (`T-713`).
>
> **Verificação:** `.venv/bin/python -m ruff check <arquivos tocados>`, `.venv/bin/python -m mypy <arquivos tocados>` e `.venv/bin/python -m pytest -q <arquivos tocados>`. A suíte `tests/app_aluno` tem 28 falhas preexistentes (plano/PDF); o critério é "nenhuma falha nova". Testes `requer_banco` só rodam com `DATABASE_URL`; sem ela ficam `skipped` e a tarefa registra isso.
>
> **Nenhuma migração, tabela, rota ou dependência nova** (plano §1).

## Progresso

`4/4 tarefas concluídas` (2026-12-07). `T-710`: o teste de banco ficou `skipped` (sem `DATABASE_URL` na máquina); roda na pipeline só se ela tiver banco. Suíte completa: 28 falhas, as mesmas da `main` (plano/PDF e 6 testes estáticos), nenhuma nova

---

### `T-710` — Listar só revisores ativos

- **Tipo:** `Data`
- **Dependências:** nenhuma
- **Rastreia:** `RF-721`
- **Arquivos:** `persistencia/app_aluno/contas.py`, `tests/app_aluno/integracao/test_persistencia_contas.py`

**Descrição.** `listar_revisores_ativos() -> tuple[Conta, ...]` ao lado de `listar_revisores`: mesmo SQL com `AND bloqueado_em IS NULL`, mesma ordem e mesmo tratamento de erro. Não altera `listar_revisores` (usada pela administração).

**Critérios de aceite**

- [x] Devolve só contas com `e_revisor = true` e `bloqueado_em` nulo
- [x] Teste (`requer_banco`): revisor ativo, revisor bloqueado e aluno → só o ativo volta
- [x] `listar_revisores` continua devolvendo os bloqueados (teste existente verde)

**Status:** `[x] concluída (2026-12-07)`

---

### `T-711` — Mensagem `caso_para_revisao`

- **Tipo:** `Feature`
- **Dependências:** nenhuma
- **Rastreia:** `RF-722`, `OQ-720`
- **Arquivos:** `app/notificacao/textos/emails.yaml`, `app/notificacao/mensagens.py`, `tests/app_aluno/test_mensagens_de_email.py` (ou o arquivo de testes de `mensagens.py` existente)

**Descrição.** Bloco `caso_para_revisao` no YAML (assunto e corpo, com `{email}` e `{link}`), nome adicionado a `_MENSAGENS_ESPERADAS` e função `caso_para_revisao(email_do_aluno) -> Mensagem` com `_url_base()` no link. Redação do plano §5, rascunho pendente de aprovação.

**Critérios de aceite**

- [x] O corpo contém o e-mail do aluno e a URL base, e não contém o texto `{`
- [x] A mensagem não contém `CASO_ID` nem valor financeiro (a função não recebe nada além do e-mail)
- [x] `_textos()` carrega o YAML com a mensagem nova; os testes das outras três mensagens seguem verdes

**Status:** `[x] concluída (2026-12-07)`

---

### `T-712` — Avisar os revisores ao chegar em `AGUARDANDO_REVISAO`

- **Tipo:** `Feature`
- **Dependências:** `T-710`, `T-711`
- **Rastreia:** `RF-720`, `RF-723`, `RF-724`, `RF-725`, `RF-726`, `RF-727`, `AC-740`, `AC-741`, `AC-742`
- **Arquivos:** `app/http/rotas_calculo.py`, `tests/app_aluno/test_aviso_de_caso_para_revisao.py`

**Descrição.** `_avisar_revisores(caso_id, repositorio_casos, repositorio_contas, enviador)`: busca o caso, a conta do aluno e os revisores ativos, monta a mensagem uma vez e envia a cada um, com `try/except Exception` por destinatário e em volta de tudo (plano §8); falha vai ao log com `CASO_ID` e a classe do erro, sem e-mail. Chamada em `_executar_e_avancar` com `run_in_threadpool`, **depois** de `_gravar_snapshot_e_avancar` e só quando houve snapshot. `disparar_calculo` recebe `repositorio_contas` (`obter_repositorio_contas`) e `enviador` (`obter_enviador`) por `Depends` e repassa a `_executar_e_avancar`.

**Critérios de aceite**

- [x] `AC-740`: dois revisores ativos, um e-mail para cada
- [x] `AC-741`: bloqueado e aluno não recebem
- [x] `AC-742`: corpo com o e-mail do aluno e a URL base, sem `CASO_ID`
- [x] O aviso roda depois da transição: com o envio levantando erro, o estado final do caso é `AGUARDANDO_REVISAO`
- [x] Os testes existentes de `rotas_calculo` e `test_coleta_para_motor.py` seguem verdes (enviador em memória por padrão nos testes)

**Status:** `[x] concluída (2026-12-07)`

---

### `T-713` — Falhas, reentrada e ausência de aviso nas outras transições

- **Tipo:** `Test`
- **Dependências:** `T-712`
- **Rastreia:** `RF-723`, `RF-724`, `RF-725`, `RF-726`, `AC-743`, `AC-744`, `AC-745`, `AC-746`, `AC-747`, `EC-720`, `EC-721`
- **Arquivos:** `tests/app_aluno/test_aviso_de_caso_para_revisao.py`

**Descrição.** Cobre o que `T-712` não cobre: falhas e fronteiras.

**Critérios de aceite**

- [x] `AC-743`: envio falha para todos → caso em `AGUARDANDO_REVISAO` e evento `snapshot_anexado` gravado
- [x] `AC-744`: falha no primeiro, o segundo recebe
- [x] `AC-745`: busca de revisores levanta → caso segue, nada enviado
- [x] `AC-746`: reprovação, novo cálculo, nova entrada em `AGUARDANDO_REVISAO` → novo e-mail
- [x] `AC-747`: criação de conta, consentimento, coleta e `ERRO_DE_CALCULO` não enviam
- [x] `EC-720`: sem revisor ativo, nada enviado e sem erro
- [x] `EC-721`: `URL_BASE_APP` ausente → aviso falha no log, caso avança
- [x] `ruff`, `mypy` e `pytest` dos arquivos tocados limpos; nenhuma falha nova em `tests/app_aluno`

**Status:** `[x] concluída (2026-12-07)`

---

## Cobertura de requisitos

| Requisito | Tarefas |
| --------- | ------- |
| `RF-720` | `T-712` |
| `RF-721` | `T-710`, `T-712` |
| `RF-722` | `T-711`, `T-712` |
| `RF-723` | `T-712`, `T-713` |
| `RF-724` | `T-712`, `T-713` |
| `RF-725` | `T-712`, `T-713` |
| `RF-726` | `T-712`, `T-713` |
| `RF-727` | `T-712` |

Critérios: `AC-740` (`T-712`) · `AC-741` (`T-712`) · `AC-742` (`T-712`) · `AC-743`–`AC-747` (`T-713`).
Casos de borda: `EC-720`, `EC-721` (`T-713`) · `EC-722`, `EC-723` (sem mudança de código) · `EC-724` (aceito, `RSK-720`).
Requisitos sem tarefa: nenhum. Unidades do plano: `U-720` (`T-710`) · `U-721` (`T-711`) · `U-722` (`T-712`, `T-713`).
