from sqlmodel import Session, select

from app.database import engine
from app.models.application import Application
from app.models.listing import Listing
from app.models.subscription import Subscription


def is_subscribed(graduate_id: int) -> bool:
    with Session(engine) as session:
        subscription = session.exec(
            select(Subscription).where(
                Subscription.graduate_id == graduate_id
            )
        ).first()
        return subscription is not None


def get_listing(listing_id: int) -> Listing | None:
    with Session(engine) as session:
        return session.get(Listing, listing_id)


def active_application(
    graduate_id: int,
    listing_id: int,
) -> Application | None:
    with Session(engine) as session:
        return session.exec(
            select(Application)
            .where(
                Application.graduate_id == graduate_id,
                Application.listing_id == listing_id,
                Application.status != "rejected",
            )
            .order_by(Application.id)
        ).first()
