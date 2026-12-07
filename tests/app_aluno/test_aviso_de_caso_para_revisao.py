"""Aviso aos revisores quando o caso chega a `AGUARDANDO_REVISAO` —
`aviso-de-caso-para-revisao` (`RF-720`–`RF-727`, `AC-740`–`AC-747`).

Chama `_avisar_revisores` e `_executar_e_avancar` direto, com dublês em
memória: o que importa aqui é quem recebe, o que vai no e-mail e que nada do
aviso desfaz o avanço do caso — não o cálculo do plano, que outros testes
cobrem.

REGRAS: `RF-720`, `RF-721`, `RF-722`, `RF-723`, `RF-724`, `RF-725`, `RF-726`
"""

from __future__ import annotations

import asyncio
import logging
import re
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from app.http import rotas_calculo
from app.http.rotas_calculo import _avisar_revisores, _executar_e_avancar
from app.notificacao.email import EnviadorEmMemoria
from persistencia.app_aluno.contas import Conta

_CASO_ID = "CASO_TESTE_AVISO"
_EMAIL_ALUNO = "aluno@exemplo.com"
_URL = "https://piq.exemplo.br"


def _conta(email: str, *, revisor: bool = True, bloqueada: bool = False) -> Conta:
    return Conta(
        conta_id=f"CONTA_{email}",
        email=email,
        senha_hash=None,
        criado_em=datetime(2026, 12, 7, tzinfo=UTC),
        e_revisor=revisor,
        bloqueado_em=datetime(2026, 12, 7, tzinfo=UTC) if bloqueada else None,
    )


class _Casos:
    def buscar(self, caso_id: str) -> Any:
        return SimpleNamespace(conta_id="CONTA_ALUNO")


class _Contas:
    def buscar_por_id(self, conta_id: str) -> Conta:
        return _conta(_EMAIL_ALUNO, revisor=False)


class _EnviadorQueFalha(EnviadorEmMemoria):
    """Falha para os destinatários em `falham`, entrega aos demais."""

    def __init__(self, falham: set[str]) -> None:
        super().__init__()
        self._falham = falham

    def enviar(self, destinatario: str, assunto: str, corpo: str) -> None:
        if destinatario in self._falham:
            raise RuntimeError("SES fora do ar")
        super().enviar(destinatario, assunto, corpo)


@pytest.fixture(autouse=True)
def _url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("URL_BASE_APP", _URL)


def _avisar(revisores: Any, enviador: EnviadorEmMemoria) -> None:
    _avisar_revisores(_CASO_ID, _Casos(), _Contas(), revisores, enviador)  # type: ignore[arg-type]


def test_ac740_cada_revisor_ativo_recebe_um_email() -> None:
    enviador = EnviadorEmMemoria()

    _avisar(lambda: (_conta("a@x.com"), _conta("b@x.com")), enviador)

    assert sorted(d for d, _, _ in enviador.enviados) == ["a@x.com", "b@x.com"]


def test_ac741_so_quem_o_listador_devolve_recebe() -> None:
    """Quem é "ativo" é decisão de `listar_revisores_ativos` (testada em
    `test_persistencia_contas`, com banco); o aviso envia a exatamente quem
    a lista traz, sem refiltrar."""
    from persistencia.app_aluno import contas

    todas = (_conta("ativo@x.com"), _conta("fora@x.com", bloqueada=True))
    original = contas.listar_revisores
    contas.listar_revisores = lambda: todas
    try:
        ativos = contas.listar_revisores_ativos()
    finally:
        contas.listar_revisores = original
    assert [c.email for c in ativos] == ["ativo@x.com"]


def test_ac742_corpo_com_email_do_aluno_e_url_sem_caso_id() -> None:
    enviador = EnviadorEmMemoria()

    _avisar(lambda: (_conta("a@x.com"),), enviador)

    _, assunto, corpo = enviador.enviados[0]
    assert assunto.strip()
    assert _EMAIL_ALUNO in corpo
    assert _URL in corpo
    assert "CASO_" not in corpo


def test_ac743_falha_do_envio_nao_levanta() -> None:
    enviador = _EnviadorQueFalha({"a@x.com", "b@x.com"})

    _avisar(lambda: (_conta("a@x.com"), _conta("b@x.com")), enviador)

    assert enviador.enviados == []


def test_ac744_falha_no_primeiro_o_segundo_recebe() -> None:
    enviador = _EnviadorQueFalha({"a@x.com"})

    _avisar(lambda: (_conta("a@x.com"), _conta("b@x.com")), enviador)

    assert [d for d, _, _ in enviador.enviados] == ["b@x.com"]


def test_ac745_busca_de_revisores_que_levanta_nao_propaga() -> None:
    enviador = EnviadorEmMemoria()

    def quebra() -> tuple[Conta, ...]:
        raise ConnectionError("banco fora")

    _avisar(quebra, enviador)

    assert enviador.enviados == []


def test_ac746_nova_entrada_em_aguardando_revisao_avisa_de_novo() -> None:
    enviador = EnviadorEmMemoria()

    _avisar(lambda: (_conta("a@x.com"),), enviador)
    _avisar(lambda: (_conta("a@x.com"),), enviador)

    assert len(enviador.enviados) == 2


def test_ec720_sem_revisor_ativo_nada_e_enviado(caplog: pytest.LogCaptureFixture) -> None:
    enviador = EnviadorEmMemoria()

    with caplog.at_level(logging.INFO, logger="app.http.rotas_calculo"):
        _avisar(tuple, enviador)

    assert enviador.enviados == []
    assert "nenhum revisor ativo" in caplog.text


def test_ec721_url_base_ausente_nao_propaga(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("URL_BASE_APP", raising=False)
    enviador = EnviadorEmMemoria()

    _avisar(lambda: (_conta("a@x.com"),), enviador)

    assert enviador.enviados == []


def test_rf727_log_de_falha_nao_traz_email_de_ninguem(
    caplog: pytest.LogCaptureFixture,
) -> None:
    enviador = _EnviadorQueFalha({"a@x.com"})

    with caplog.at_level(logging.WARNING, logger="app.http.rotas_calculo"):
        _avisar(lambda: (_conta("a@x.com"),), enviador)

    assert _CASO_ID in caplog.text
    assert "a@x.com" not in caplog.text
    assert _EMAIL_ALUNO not in caplog.text


# --- o gancho: depois da transição, e só quando há snapshot ---------------


def _rodar_executar_e_avancar(
    monkeypatch: pytest.MonkeyPatch, snapshot: object | None
) -> list[str]:
    ordem: list[str] = []

    async def calculo(*_: Any) -> object | None:
        return snapshot

    monkeypatch.setattr(rotas_calculo, "executar_calculo_com_timeout_async", calculo)
    monkeypatch.setattr(
        rotas_calculo, "_gravar_snapshot_e_avancar", lambda *_: ordem.append("transicao")
    )
    asyncio.run(
        _executar_e_avancar(None, None, None, lambda: ordem.append("aviso"))  # type: ignore[arg-type]
    )
    return ordem


def test_aviso_roda_depois_da_transicao(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _rodar_executar_e_avancar(monkeypatch, object()) == ["transicao", "aviso"]


def test_ac747_calculo_sem_snapshot_nao_avisa(monkeypatch: pytest.MonkeyPatch) -> None:
    """`ERRO_DE_CALCULO`/timeout: nenhum snapshot, nenhum aviso (`RF-726`)."""
    assert _rodar_executar_e_avancar(monkeypatch, None) == []


def test_ac747_so_o_ponto_de_entrada_em_revisao_avisa() -> None:
    """Conta, consentimento e coleta não avisam (`RF-726`): a mensagem só é
    pedida em `rotas_calculo.py`, e lá só por `_avisar_revisores`."""
    raiz = Path(__file__).resolve().parents[2] / "app"
    usos = [
        str(arquivo.relative_to(raiz))
        for arquivo in raiz.rglob("*.py")
        if re.search(r"(?<!def )(?<!\w)caso_para_revisao\(", arquivo.read_text(encoding="utf-8"))
        and arquivo.name not in {"mensagens.py"}
    ]
    assert usos == ["http/rotas_calculo.py"]
