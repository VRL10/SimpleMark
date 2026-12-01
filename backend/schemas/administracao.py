"""Entradas e saídas das rotas de administração (/administracao)."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from models.models import Paciente, Profissional
from models.administracao import LogAcaoAdministrador


class BanirEntrada(BaseModel):
    """Corpo opcional dos endpoints de banimento de profissional e de paciente.

    O motivo (até 500 caracteres) vai para o log da ação. Campos extras são
    recusados.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    motivo: str | None = Field(default=None, max_length=500)


StatusConta = Literal["ativo", "pendente", "inativo"]


class ProfissionalIdResposta(BaseModel):
    """Identificadores, dados de contato e situação da conta de um profissional.

    status: "ativo", "pendente" ou "inativo" após ação administrativa.
    """

    id_profissional: int
    id_usuario: uuid.UUID
    nome: str
    email: str
    cpf: str
    telefone: str
    status: StatusConta
    inativado_admin: bool = False

    @classmethod
    def de_profissional(
        cls, profissional: Profissional, inativo: bool = False
    ) -> "ProfissionalIdResposta":
        """Monta a resposta a partir do modelo, com os dados do usuário.

        Args:
            profissional (Profissional): Profissional com o usuário carregado.

        Returns:
            ProfissionalIdResposta: Resposta com o status atual da conta.
        """
        usuario = profissional.usuario
        return cls(
            id_profissional=profissional.id_profissional,
            id_usuario=profissional.id_usuario,
            nome=usuario.nome,
            email=usuario.email,
            cpf=usuario.cpf,
            telefone=usuario.telefone,
            status="inativo" if inativo else "ativo" if usuario.status else "pendente",
            inativado_admin=inativo,
        )


class PacienteIdResposta(BaseModel):
    """Identificadores, dados de contato e situação da conta de um paciente.

    status: "ativo" ou "inativo".
    """

    id_paciente: int
    id_usuario: uuid.UUID
    nome: str
    email: str
    cpf: str
    telefone: str
    status: StatusConta
    inativado_admin: bool = False

    @classmethod
    def de_paciente(
        cls, paciente: Paciente, inativado_admin: bool = False
    ) -> "PacienteIdResposta":
        """Monta a resposta a partir do modelo, com os dados do usuário.

        Args:
            paciente (Paciente): Paciente com o usuário carregado.

        Returns:
            PacienteIdResposta: Resposta com status ``"ativo"`` ou ``"inativo"``.
        """
        usuario = paciente.usuario
        return cls(
            id_paciente=paciente.id_paciente,
            id_usuario=paciente.id_usuario,
            nome=usuario.nome,
            email=usuario.email,
            cpf=usuario.cpf,
            telefone=usuario.telefone,
            status="ativo" if usuario.status else "inativo",
            inativado_admin=inativado_admin,
        )


class IdsUsuariosResposta(BaseModel):
    """Resposta de GET /administracao/usuarios/ids: profissionais e pacientes."""

    profissionais: list[ProfissionalIdResposta]
    pacientes: list[PacienteIdResposta]


class LogAcaoResposta(BaseModel):
    """Ação registrada de um administrador, na resposta de GET
    /administracao/logs.
    """

    model_config = ConfigDict(from_attributes=True)

    id_log: int
    id_administrador: int
    acao: str
    alvo_tipo: str
    alvo_id: int
    id_usuario_alvo: uuid.UUID | None
    detalhe: str | None
    realizada_em: datetime

    @classmethod
    def de_log(cls, log: LogAcaoAdministrador) -> "LogAcaoResposta":
        """Converte o registro do banco na resposta.

        Args:
            log (LogAcaoAdministrador): Registro da ação do administrador.

        Returns:
            LogAcaoResposta: Ação convertida para a resposta.
        """
        return cls.model_validate(log)