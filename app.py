from __future__ import annotations

import os
from datetime import date, datetime, timedelta
from functools import wraps
from typing import Any, Callable, TypeVar, cast

from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from booking.models import User
from booking.service import BookingService, BusinessRuleError


F = TypeVar("F", bound=Callable[..., Any])


def create_app(testing: bool = False) -> Flask:
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("GOLF_BOOKING_SECRET", "local-experiment-only"),
        TESTING=testing,
    )
    service = BookingService()
    app.extensions["booking_service"] = service

    def login_required(view: F) -> F:
        @wraps(view)
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            if "user_id" not in session:
                return redirect(url_for("login", next=request.path))
            return view(*args, **kwargs)

        return cast(F, wrapped)

    def current_user() -> User | None:
        user_id = session.get("user_id")
        return service.get_user(user_id) if user_id else None

    @app.context_processor
    def inject_navigation() -> dict[str, Any]:
        return {"current_user": current_user()}

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "application": "golf-booking-lab"}

    @app.route("/login", methods=["GET", "POST"])
    def login() -> Any:
        if request.method == "POST":
            try:
                user = service.login(
                    request.form.get("phone", ""),
                    request.form.get("password", ""),
                )
            except BusinessRuleError as exc:
                flash(str(exc), "error")
            else:
                session.clear()
                session["user_id"] = user.user_id
                destination = request.args.get("next")
                return redirect(destination or url_for("venues"))
        return render_template("login.html")

    @app.get("/logout")
    def logout() -> Any:
        session.clear()
        flash("已安全退出。", "success")
        return redirect(url_for("login"))

    @app.get("/")
    def index() -> Any:
        return redirect(url_for("venues") if current_user() else url_for("login"))

    @app.get("/venues")
    @login_required
    def venues() -> Any:
        query = request.args.get("q", "")
        venue_type = request.args.get("type", "")
        results = service.list_venues(query, venue_type)
        all_venues = service.list_venues()
        types = sorted({item.venue_type for item in all_venues})
        return render_template(
            "venues.html",
            venues=results,
            query=query,
            selected_type=venue_type,
            types=types,
        )

    @app.route("/venues/<venue_id>/book", methods=["GET", "POST"])
    @login_required
    def book_venue(venue_id: str) -> Any:
        user = current_user()
        if user is None:
            return redirect(url_for("login"))
        try:
            venue = service.get_venue(venue_id)
        except BusinessRuleError:
            abort(404)

        tomorrow = date.today() + timedelta(days=1)
        form = {
            "booking_date": request.form.get("booking_date", tomorrow.isoformat()),
            "start_time": request.form.get("start_time", "10:00"),
            "end_time": request.form.get("end_time", "11:30"),
            "party_size": request.form.get("party_size", "2"),
            "notes": request.form.get("notes", ""),
        }

        if request.method == "POST":
            try:
                reservation = service.create_reservation(
                    venue_id=venue_id,
                    user_id=user.user_id,
                    booking_date=date.fromisoformat(form["booking_date"]),
                    start_time=form["start_time"],
                    end_time=form["end_time"],
                    party_size=int(form["party_size"]),
                    notes=form["notes"],
                )
            except (BusinessRuleError, ValueError) as exc:
                flash(str(exc), "error")
            else:
                flash(
                    f"预约成功，订单 {reservation.reservation_id}，实付 ¥{reservation.total_price}。",
                    "success",
                )
                return redirect(url_for("reservations"))

        time_options: list[str] = []
        cursor = datetime.combine(tomorrow, venue.open_time)
        closing = datetime.combine(tomorrow, venue.close_time)
        while cursor <= closing:
            time_options.append(cursor.strftime("%H:%M"))
            cursor += timedelta(minutes=30)
        return render_template(
            "booking_form.html",
            venue=venue,
            form=form,
            time_options=time_options,
        )

    @app.get("/reservations")
    @login_required
    def reservations() -> Any:
        user = current_user()
        if user is None:
            return redirect(url_for("login"))
        records = [
            {"reservation": item, "venue": service.venue_for(item)}
            for item in service.list_user_reservations(user.user_id)
        ]
        return render_template("reservations.html", records=records)

    @app.post("/reservations/<reservation_id>/cancel")
    @login_required
    def cancel_reservation(reservation_id: str) -> Any:
        user = current_user()
        if user is None:
            return redirect(url_for("login"))
        try:
            reservation = service.cancel_reservation(reservation_id, user.user_id)
        except BusinessRuleError as exc:
            flash(str(exc), "error")
        else:
            flash(
                f"取消成功，预计退款 ¥{reservation.refund_amount}，"
                "将在 1-3 个工作日原路退回。",
                "success",
            )
        return redirect(url_for("reservations"))

    @app.get("/evidence/<page_name>")
    def evidence(page_name: str) -> Any:
        if page_name not in {"step1", "step2", "step6"}:
            abort(404)
        return render_template(f"evidence_{page_name}.html")

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050, debug=False)

