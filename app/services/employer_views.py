from __future__ import annotations

from typing import Any

from sqlmodel import Session, select

from app.database import engine
from app.models.application import Application
from app.models.listing import Listing
from app.models.user import User


def employer_listings(employer_id: int) -> list[dict[str, Any]]:
    with Session(engine) as session:
        listings = session.exec(
            select(Listing)
            .where(Listing.employer_id == employer_id)
            .order_by(Listing.id)
        ).all()
        results: list[dict[str, Any]] = []
        for listing in listings:
            applicant_count = len(
                session.exec(
                    select(Application).where(Application.listing_id == listing.id)
                ).all()
            )
            view = listing.model_dump()
            view["applicant_count"] = applicant_count
            results.append(view)
        return results


def username_for_user(user_id: int) -> str:
    with Session(engine) as session:
        user = session.get(User, user_id)
        return user.username if user else str(user_id)


def listing_for_application(application_id: int) -> Listing | None:
    with Session(engine) as session:
        application = session.get(Application, application_id)
        if application is None:
            return None
        return session.get(Listing, application.listing_id)


def listing_by_id(listing_id: int) -> Listing | None:
    with Session(engine) as session:
        return session.get(Listing, listing_id)
