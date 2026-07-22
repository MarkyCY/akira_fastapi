from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime

class HaremEntry(BaseModel):
    user_id: int  # se guardará como int, aunque en Mongo pueda venir como string numérico
    first_name: str
    date: datetime
    avatar: Optional[str] = None  # se agregará tras el lookup

class HaremReport(BaseModel):
    id: str = Field(alias="_id")
    fecha: datetime
    husbandos: List[HaremEntry] = []
    husbandos_count: int
    waifus: List[HaremEntry] = []
    waifus_count: int

    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True