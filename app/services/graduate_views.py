from sqlmodel import Session, select

from app.database import engine
from app.models.application import Application
from app.models.listing import Listing
from app.models.notification import Notification
from app.models.subscription import Subscription
from app.services import applications
from app.services.application_history import application_history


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


def my_applications_view(graduate_id: int) -> list[dict]:
    application_views = applications.my_applications(graduate_id)
    if not application_views:
        return []

    listing_ids = {application["listing_id"] for application in application_views}
    with Session(engine) as session:
        listings_by_id = {
            listing.id: listing
            for listing in session.exec(
                select(Listing).where(Listing.id.in_(listing_ids))
            ).all()
        }

    application_views.reverse()
    for application_view in application_views:
        listing = listings_by_id.get(application_view["listing_id"])
        if listing is None:
            application_view["title"] = "Listing no longer available"
            application_view["company"] = ""
        else:
            application_view["title"] = listing.title
            application_view["company"] = listing.company
        application_view["status_history"] = application_history(
            application_view["id"]
        ).get("status_history", [])
    return application_views


def notifications_for(user_id: int) -> list[Notification]:
    with Session(engine) as session:
        return session.exec(
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(Notification.id.desc())
        ).all()
