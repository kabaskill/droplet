"""Private saved locations and compatibility URLs."""

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, StrictBool

from backend.api.errors import fail
from backend.auth.dependencies import CurrentUser
from backend.models.database import session_scope
from backend.repositories.discovery import location
from backend.repositories.saved_places import change_place, list_places

water_router = APIRouter(prefix="/api/water", tags=["Saved places"])


class PlaceChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    isDefault: StrictBool = False


class SavedLocation(BaseModel):
    regionId: str
    isDefault: bool


class SavedLocationSummary(SavedLocation):
    name: str | None = None
    municipality: str | None = None
    district: str | None = None
    state: str | None = None


class Removal(BaseModel):
    status: str


@water_router.get("/places", response_model=list[SavedLocationSummary], response_model_exclude_none=True)
def places(user: CurrentUser):
    with session_scope() as session:
        return list_places(session, user["subject"])


@water_router.put("/places/{region_id}", response_model=SavedLocation)
def save_place(region_id: str, user: CurrentUser, body: PlaceChange | None = None):
    with session_scope() as session:
        if (not region_id.startswith("bkg:") or session.get_bind().dialect.name != "postgresql"
                or not location(session, region_id)):
            fail(404, "unknown_region", "Unknown region")
        return change_place(session, user["subject"], region_id,
                            default=body.isDefault if body and "isDefault" in body.model_fields_set else None)


@water_router.delete("/places/{region_id}", response_model=Removal)
def delete_place(region_id: str, user: CurrentUser):
    with session_scope() as session:
        return change_place(session, user["subject"], region_id, remove=True)
