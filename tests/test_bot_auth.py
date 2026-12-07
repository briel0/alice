"""Portão de acesso do bot: só o dono, em chat privado, e ninguém sem ALLOWED_TELEGRAM_USER_ID."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from telegram.ext import ApplicationHandlerStop

from src import bot

DONO = 111
ESTRANHO = 222


def _update(user_id, chat_type="private", callback=False):
    return SimpleNamespace(
        effective_user=SimpleNamespace(id=user_id),
        effective_chat=SimpleNamespace(id=user_id, type=chat_type),
        message=None if callback else SimpleNamespace(reply_text=AsyncMock()),
        callback_query=SimpleNamespace(answer=AsyncMock()) if callback else None,
    )


@pytest.fixture(autouse=True)
def update_falso(monkeypatch):
    # O auth_gate só trata objetos Update; aqui o update é um SimpleNamespace
    monkeypatch.setattr(bot, "Update", SimpleNamespace)


@pytest.fixture
def com_dono(monkeypatch):
    monkeypatch.setattr(bot, "ALLOWED_TELEGRAM_USER_ID", DONO)


@pytest.fixture
def sem_dono(monkeypatch):
    monkeypatch.setattr(bot, "ALLOWED_TELEGRAM_USER_ID", None)


def test_dono_em_privado_passa(com_dono):
    u = _update(DONO)
    assert bot.is_authorized(u)
    asyncio.run(bot.auth_gate(u, None))  # não levanta


def test_estranho_e_barrado_sem_resposta(com_dono):
    u = _update(ESTRANHO)
    with pytest.raises(ApplicationHandlerStop):
        asyncio.run(bot.auth_gate(u, None))
    u.message.reply_text.assert_not_called()


def test_dono_em_grupo_e_barrado(com_dono):
    u = _update(DONO, chat_type="group")
    with pytest.raises(ApplicationHandlerStop):
        asyncio.run(bot.auth_gate(u, None))
    u.message.reply_text.assert_not_called()


def test_botao_de_estranho_e_barrado(com_dono):
    u = _update(ESTRANHO, callback=True)
    with pytest.raises(ApplicationHandlerStop):
        asyncio.run(bot.auth_gate(u, None))
    u.callback_query.answer.assert_awaited_once()


def test_sem_configuracao_ninguem_passa_e_mostra_o_id(sem_dono):
    u = _update(DONO)
    assert not bot.is_authorized(u)
    with pytest.raises(ApplicationHandlerStop):
        asyncio.run(bot.auth_gate(u, None))
    assert str(DONO) in u.message.reply_text.call_args.args[0]
