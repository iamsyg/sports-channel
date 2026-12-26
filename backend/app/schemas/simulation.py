from uuid import UUID

from pydantic import BaseModel


class SimulationStatusResponse(BaseModel):
    match_id: UUID
    simulator_running: bool
    match_paused: bool
