"""Agenda de horários do profissional por vínculo com a especialidade."""

from core.excecoes import ErroNegocio
from models.models import DataHorario, ProfissionalEspecialidade
from repositories import horarios_profissional as horario_repository

def listar_horarios(db, id_esp_prof: int, data=None, data_inicio=None, data_fim=None):
    """Busca os horarios de um profissional com base no vinculo com a especialidade.

    Args:
        db: Sessão do banco de dados.
        id_esp_prof (int): ID do vínculo entre profissional e especialidade.
        data (date | None): Data exata para filtrar os horarios.
        data_inicio (date | None): Data inicial do período (inclusive).
        data_fim (date | None): Data final do período (inclusive).

    Returns:
        List[DataHorario]: Lista de horarios encontrados.
    """
    
    return horario_repository.listar(
        db,
        id_esp_prof=id_esp_prof,
        data_consulta=data,
        data_inicio=data_inicio,
        data_fim=data_fim,
    )

def criar_horarios_em_lote(db, dados_lote):
    
    """Cadastra os novos horarios de um profissional.

    Horários que já existem na mesma data e hora de início são ignorados. Em
    qualquer erro faz rollback e relança.

    Args:
        db: Sessão do banco de dados.
        dados_lote (HorariosEmLoteCreate): Dados contendo o ID do vínculo entre
            profissional e especialidade, as datas e os horarios a serem
            cadastrados.

    Returns:
        dict: Mensagem de sucesso e quantidade de horários criados.

    Raises:
        LookupError: Se o vínculo entre profissional e especialidade não existir.
    """
    
    try:
        vinculo_existe = db.query(ProfissionalEspecialidade).filter(
            ProfissionalEspecialidade.id_esp_prof == dados_lote.id_esp_prof
        ).first()

        if not vinculo_existe:
            raise LookupError("Vínculo entre profissional e especialidade não encontrado.")

        chaves_no_lote = set()
        criados = 0
        for data_consulta in dados_lote.datas:
            for item in dados_lote.lista_horarios:
                chave = (data_consulta, item.hora_inicio)
                if chave in chaves_no_lote:
                    continue
                chaves_no_lote.add(chave)
                if not horario_repository.existe_horario(
                    db,
                    dados_lote.id_esp_prof,
                    data_consulta,
                    item.hora_inicio,
                ):
                    horario_repository.criar(
                        db,
                        DataHorario(
                            id_esp_prof=dados_lote.id_esp_prof,
                            data_consulta=data_consulta,
                            hora_inicio=item.hora_inicio,
                            hora_fim=item.hora_fim,
                            ocupado=False
                        ),
                    )
                    criados += 1

        db.commit()
        return {"status": "success", "message": "Horarios processados com sucesso!", "criados": criados}

    except Exception:
        db.rollback()
        raise

def deletar_horario(db, id_horario: int):
    
    """Deleta um horario específico com base no ID fornecido.

    Args:
        db: Sessão do banco de dados.
        id_horario (int): ID do horario a ser deletado.

    Returns:
        dict: Mensagem de sucesso ou None se o horario não for encontrado.

    Raises:
        ErroNegocio: 409 se o horário já estiver reservado.
    """
    
    
    horario = horario_repository.buscar_por_id(db, id_horario)
    if not horario:
        return None
    if horario.ocupado:
        raise ErroNegocio("Horários já reservados não podem ser removidos.", 409)
    horario_repository.deletar(db, horario)
    db.commit()
    return {"msg": "Horario removido"}

def atualizar_horario(db, id_horario: int, dados_atualizacao):
    
    """Atualiza um horario específico com base no ID fornecido.

    Args:
        db: Sessão do banco de dados.
        id_horario (int): ID do horario a ser atualizado.
        dados_atualizacao: Dados contendo os novos ``hora_inicio`` e ``hora_fim``.

    Returns:
        DataHorario: Horário atualizado, ou None se o horario não for encontrado.

    Raises:
        ErroNegocio: 409 se o horário já estiver reservado.
    """
    
    horario_existente = horario_repository.buscar_por_id(db, id_horario)
    if not horario_existente:
        return None
    if horario_existente.ocupado:
        raise ErroNegocio("Horários já reservados não podem ser alterados.", 409)
    horario = horario_repository.atualizar_por_id(db, id_horario=id_horario, novo_inicio=dados_atualizacao.hora_inicio, novo_fim=dados_atualizacao.hora_fim)
    db.commit()
    db.refresh(horario)
    return horario