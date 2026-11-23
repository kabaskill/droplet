from sqlalchemy import select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from backend.models.water import SavedPlace


def list_places(session, subject):
    if session.get_bind().dialect.name == "postgresql":
        return session.execute(text("""
            SELECT s.region_id AS "regionId", s.is_default AS "isDefault",
                   p.name, p.municipality, p.district, p.state
            FROM saved_places s LEFT JOIN discovery_locations p ON p.id = s.region_id
            WHERE s.user_subject = :subject
            ORDER BY p.name, p.district, s.region_id
        """), {"subject": subject}).mappings().all()
    rows = session.scalars(select(SavedPlace).where(SavedPlace.user_subject == subject))
    return [{"regionId": row.region_id, "isDefault": row.is_default} for row in rows]


def change_place(session, subject, region_id, *, remove=False, default=None):
    postgres = session.get_bind().dialect.name == "postgresql"
    if postgres:
        session.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:subject, 0))"), {"subject": subject})
    row = session.get(SavedPlace, (subject, region_id))
    if remove:
        if row:
            session.delete(row)
        return {"status": "removed"}
    if default is None:
        default = row.is_default if row else False
    if default:
        session.execute(update(SavedPlace).where(SavedPlace.user_subject == subject).values(is_default=False))
    insert = pg_insert if postgres else sqlite_insert
    statement = insert(SavedPlace).values(user_subject=subject, region_id=region_id, is_default=default)
    session.execute(statement.on_conflict_do_update(
        index_elements=["user_subject", "region_id"], set_={"is_default": default}
    ))
    return {"regionId": region_id, "isDefault": default}
