"""Entradas e saídas da agenda do profissional (/profissional/horarios)."""

from pydantic import BaseModel, Field, model_validator
from typing import List, Optional
from datetime import date, time

class ItemHorarioItem(BaseModel):
    """Janela de horário, repetida em cada data do lote."""

    hora_inicio: time = Field(..., examples=["08:00:00"])
    hora_fim: time = Field(..., examples=["09:00:00"])

    @model_validator(mode="after")
    def validar_intervalo(self):
        """Garante que o horário final seja posterior ao inicial."""
        if self.hora_fim <= self.hora_inicio:
            raise ValueError("O horário final deve ser depois do horário inicial.")
        return self

class HorariosEmLoteCreate(BaseModel):
    """Corpo de POST /profissional/horarios.

    Cria cada horário de lista_horarios em cada uma das datas, para o vínculo
    profissional-especialidade.
    """

    id_esp_prof: int
    datas: List[date] = Field(..., min_length=1)
    lista_horarios: List[ItemHorarioItem] = Field(..., min_length=1)
    
class HorariosUpdate(BaseModel):
    """Corpo de PUT /profissional/horarios/{id_horario}."""

    hora_inicio: time = Field(..., examples=["08:00:00"])
    hora_fim: time = Field(..., examples=["09:00:00"])

    @model_validator(mode="after")
    def validar_intervalo(self):
        """Garante que o horário final seja posterior ao inicial."""
        if self.hora_fim <= self.hora_inicio:
            raise ValueError("O horário final deve ser depois do horário inicial.")
        return self

class HorarioOut(BaseModel):
    """Horário da agenda, na resposta de GET /profissional/horarios."""

    id_horario: int
    id_esp_prof: int
    data_consulta: date
    hora_inicio: time
    hora_fim: time
    ocupado: bool

    model_config = {"from_attributes": True}  # <-- CORREÇÃO: sintaxe Pydantic v2