"""Testes da listagem de usuários da administração (situação real da conta)."""

import uuid
from datetime import date

import pytest

from dependencies.autenticacao import administrador_atual
from models.acesso import SessaoLogin
from models.models import Administrador, Usuario
from routers.administracao import router as administracao_router
from services.LoginService.autenticacao import ServicoAutenticacao
from core.excecoes import ErroNegocio
from core.tempo import agora_utc


@pytest.fixture
def client_admin(app, client):
    """Cliente com as rotas da administração e um administrador logado."""
    app.include_router(administracao_router, prefix="/api/v1")
    app.dependency_overrides[administrador_atual] = lambda: None
    yield client
    app.dependency_overrides.pop(administrador_atual, None)


def test_lista_status_cpf_e_telefone(client_admin, db, cenario):
    pendente = db.get(Usuario, cenario["profissionais"][2].id_usuario)
    pendente.status = False
    db.commit()

    resposta = client_admin.get("/api/v1/administracao/usuarios/ids")

    assert resposta.status_code == 200, resposta.text
    corpo = resposta.json()
    status = {item["id_profissional"]: item["status"] for item in corpo["profissionais"]}
    assert status[cenario["profissionais"][1].id_profissional] == "ativo"
    assert status[cenario["profissionais"][2].id_profissional] == "pendente"
    paciente = corpo["pacientes"][0]
    assert paciente["status"] == "ativo"
    assert paciente["cpf"] == "000.000.0001"
    assert paciente["telefone"] == "(89) 99999-0001"


def _criar_admin(db):
    sufixo = uuid.uuid4().hex
    usuario = Usuario(
        id=uuid.uuid4(),
        nome="Admin de Teste",
        cpf=f"999.999.{sufixo[:4]}",
        orgao_emissor="SSP",
        data_nascimento=date(1980, 1, 1),
        genero="Não informado",
        telefone="(11) 99999-0000",
        email=f"admin-{sufixo}@example.com",
        status=True,
    )
    db.add(usuario)
    db.flush()
    db.add(Administrador(id_usuario=usuario.id))
    db.commit()
    return usuario


def test_inativar_paciente_encerra_sessao_e_mantem_conta_listada(
    client_admin, app, db, cenario
):
    admin = _criar_admin(db)
    app.dependency_overrides[administrador_atual] = lambda: admin
    paciente = cenario["paciente"]
    agora = agora_utc()
    sessao = SessaoLogin(
        id_usuario=paciente.id_usuario,
        criada_em=agora,
        ultima_atividade_em=agora,
    )
    db.add(sessao)
    db.commit()

    resposta = client_admin.post(
        f"/api/v1/administracao/pacientes/{paciente.id_paciente}/inativar"
    )

    assert resposta.status_code == 200, resposta.text
    db.refresh(sessao)
    assert sessao.encerrada_em is not None
    db.refresh(paciente.usuario)
    assert paciente.usuario.status is False
    with pytest.raises(ErroNegocio, match="inativada"):
        ServicoAutenticacao(db)._exigir_conta_ativa(paciente.usuario)

    lista = client_admin.get("/api/v1/administracao/usuarios/ids").json()
    registro = next(item for item in lista["pacientes"] if item["id_paciente"] == paciente.id_paciente)
    assert registro["status"] == "inativo"
    assert registro["inativado_admin"] is True

    repetida = client_admin.post(
        f"/api/v1/administracao/pacientes/{paciente.id_paciente}/inativar"
    )
    assert repetida.status_code == 409

    ativar = client_admin.post(
        f"/api/v1/administracao/pacientes/{paciente.id_paciente}/ativar"
    )
    assert ativar.status_code == 200, ativar.text
    db.refresh(paciente.usuario)
    assert paciente.usuario.status is True

    lista = client_admin.get("/api/v1/administracao/usuarios/ids").json()
    registro = next(item for item in lista["pacientes"] if item["id_paciente"] == paciente.id_paciente)
    assert registro["status"] == "ativo"
    assert registro["inativado_admin"] is False

    ativar_novamente = client_admin.post(
        f"/api/v1/administracao/pacientes/{paciente.id_paciente}/ativar"
    )
    assert ativar_novamente.status_code == 409


def test_inativar_profissional_nao_deixa_pendente_para_validacao(
    client_admin, app, db, cenario
):
    admin = _criar_admin(db)
    app.dependency_overrides[administrador_atual] = lambda: admin
    profissional = cenario["profissionais"][1]

    resposta = client_admin.post(
        f"/api/v1/administracao/profissionais/{profissional.id_profissional}/inativar"
    )

    assert resposta.status_code == 200, resposta.text
    lista = client_admin.get("/api/v1/administracao/usuarios/ids").json()
    registro = next(
        item
        for item in lista["profissionais"]
        if item["id_profissional"] == profissional.id_profissional
    )
    assert registro["status"] == "inativo"
    assert registro["inativado_admin"] is True

    pendentes = client_admin.get("/api/v1/administracao/profissionais/pendentes")
    assert pendentes.status_code == 200, pendentes.text
    assert all(
        item["id_profissional"] != profissional.id_profissional
        for item in pendentes.json()
    )

    validar = client_admin.post(
        f"/api/v1/administracao/profissionais/{profissional.id_profissional}/validar"
    )
    assert validar.status_code == 409

    ativar = client_admin.post(
        f"/api/v1/administracao/profissionais/{profissional.id_profissional}/ativar"
    )
    assert ativar.status_code == 200, ativar.text
    db.refresh(profissional.usuario)
    assert profissional.usuario.status is True

    lista = client_admin.get("/api/v1/administracao/usuarios/ids").json()
    registro = next(
        item
        for item in lista["profissionais"]
        if item["id_profissional"] == profissional.id_profissional
    )
    assert registro["status"] == "ativo"
    assert registro["inativado_admin"] is False


def test_reativar_profissional_pendente_nao_aprova_cadastro(
    client_admin, app, db, cenario
):
    admin = _criar_admin(db)
    app.dependency_overrides[administrador_atual] = lambda: admin
    profissional = cenario["profissionais"][2]
    profissional.usuario.status = False
    db.commit()

    inativar = client_admin.post(
        f"/api/v1/administracao/profissionais/{profissional.id_profissional}/inativar"
    )
    assert inativar.status_code == 200, inativar.text

    ativar = client_admin.post(
        f"/api/v1/administracao/profissionais/{profissional.id_profissional}/ativar"
    )
    assert ativar.status_code == 200, ativar.text
    db.refresh(profissional.usuario)
    assert profissional.usuario.status is False

    pendentes = client_admin.get("/api/v1/administracao/profissionais/pendentes")
    assert pendentes.status_code == 200, pendentes.text
    assert any(
        item["id_profissional"] == profissional.id_profissional
        for item in pendentes.json()
    )