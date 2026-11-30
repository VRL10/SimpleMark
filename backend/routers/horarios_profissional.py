"""Rotas de cadastro, consulta, edição e remoção dos horários do profissional."""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List
from dependencies.database import get_db
from schemas.horarios_profissional import HorariosEmLoteCreate, HorarioOut, HorariosUpdate
from services import horarios_profissionais
from datetime import date

router = APIRouter(
    prefix="/profissional/horarios",
    tags=["Horarios Profissionais"]
)

@router.get("", response_model=List[HorarioOut])  # <-- CORREcaO: serializa objetos SQLAlchemy
def listar_horarios(
    id_esp_prof: int,
    data: date | None = Query(None, description="Data no formato YYYY-MM-DD"),
    data_inicio: date | None = Query(None, description="Data inicial no formato YYYY-MM-DD"),
    data_fim: date | None = Query(None, description="Data final no formato YYYY-MM-DD"),
    db: Session = Depends(get_db)
):
    """Lista os horarios de um profissional para uma data ou periodo.

    Args:
        id_esp_prof (int): ID do vinculo entre profissional e especialidade.
        data (date | None): Data exata para filtrar os horarios no formato YYYY-MM-DD.
        data_inicio (date | None): Inicio do periodo (inclusive).
        data_fim (date | None): Fim do periodo (inclusive).
        db (Session): Sessão do banco de dados, injetada pelo FastAPI.

    Returns:
        List[HorarioOut]: Lista de horarios encontrados.

    Raises:
        HTTPException: 400 quando ``data_inicio`` for posterior a ``data_fim``.
    """
    if data_inicio and data_fim and data_inicio > data_fim:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A data inicial não pode ser posterior à data final.",
        )

    horarios = horarios_profissionais.listar_horarios(
        db=db,
        id_esp_prof=id_esp_prof,
        data=data,
        data_inicio=data_inicio,
        data_fim=data_fim,
    )
    return horarios

@router.post("", status_code=status.HTTP_201_CREATED)
def cadastrar_horarios_em_lote(
    payload: HorariosEmLoteCreate,
    db: Session = Depends(get_db)
):
    """Cadastra horarios para um profissional.

    Args:
        payload (HorariosEmLoteCreate): Dados contendo o ID do vinculo entre profissional
            e especialidade, as datas e os horarios a serem cadastrados.
        db (Session): Sessão do banco de dados, injetada pelo FastAPI.

    Returns:
        dict: Mensagem de sucesso e total de horários criados.

    Raises:
        HTTPException: 404 quando o service levanta ``LookupError``; 400 para qualquer
            outro erro ao salvar os horarios.
    """
    try:
        resultado = horarios_profissionais.criar_horarios_em_lote(db=db, dados_lote=payload)
        return {
            "status": "success",
            "message": "Horarios salvos com sucesso!",
            "criados": resultado.get("criados", 0),
        }
    except LookupError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Erro ao salvar horarios: {str(e)}"
        )

@router.delete("/{id_horario}", status_code=status.HTTP_200_OK)
def deletar_horario(id_horario: int, db: Session = Depends(get_db)):
    
    """Deleta um horario especifico de um profissional.

    Args:
        id_horario (int): ID do horario a ser deletado.
        db (Session): Sessão do banco de dados, injetada pelo FastAPI.

    Returns:
        dict: Resultado da remocao devolvido pelo service.

    Raises:
        HTTPException: Quando o horario nao e encontrado (404).
    """
    
    resultado = horarios_profissionais.deletar_horario(db, id_horario)
    if not resultado:
        raise HTTPException(status_code=404, detail="Horario nao encontrado")
    return resultado

@router.put("/{id_horario}", response_model=HorarioOut, status_code=status.HTTP_200_OK)
def atualizar_horario(id_horario: int, payload: HorariosUpdate, db: Session = Depends(get_db)):
    
    """Atualiza um horario especifico de um profissional.

    Args:
        id_horario (int): ID do horario a ser atualizado.
        payload (HorariosUpdate): Dados para atualizacao do horario.
        db (Session): Sessão do banco de dados, injetada pelo FastAPI.

    Returns:
        HorarioOut: Resultado da atualizacao devolvido pelo service.

    Raises:
        HTTPException: Quando o horario nao e encontrado (404).
    """
    
    
    resultado = horarios_profissionais.atualizar_horario(db, id_horario=id_horario, dados_atualizacao=payload)
    if not resultado:
        raise HTTPException(status_code=404, detail="Horario nao encontrado")
    return resultado