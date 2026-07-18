"""
app.py
------
Main entry point for the HMart Electronics Retail Management System.

Run with:
    python app.py

This wires together:
    database.py   - SQLAlchemy engine/session + init_db()
    models.py     - ORM models
    services.py   - business logic / seed data
    customer.py   - left pane (Customer Store)
    admin.py      - right pane (Admin Dashboard)

Layout: a single page split 60/40 into two independently-scrollable panes.
A shared, in-memory `GLOBAL_REFRESH_SIGNAL` dict is bumped whenever the admin
edits a product, so every connected customer browser picks up price/stock
changes automatically within a couple of seconds (see the polling timers in
customer.py / admin.py).
"""

from nicegui import ui

from database import init_db
import services
import customer
import admin

# Shared "something changed" signal. Any admin edit increments the tick;
# customer pages compare against their last-seen tick to know when to
# re-render. This keeps the demo simple while still working across multiple
# concurrently-connected browser tabs (which is what would happen in
# production with many simultaneous shoppers).
GLOBAL_REFRESH_SIGNAL = {"tick": 0}


def bootstrap_data():
    init_db()
    services.seed_data()


@ui.page("/")
def main_page():
    ui.query("body").style(
        "margin:0; padding:0; overflow:hidden; background:#f3f4f6;"
        "font-family:Inter,Roboto,Arial,sans-serif;"
    )
    ui.add_head_html(
        """
        <style>
            html, body, #app { height:100%; }
            ::-webkit-scrollbar { width:8px; }
            ::-webkit-scrollbar-thumb { background:#c7d2fe; border-radius:8px; }
            ::-webkit-scrollbar-track { background:transparent; }
        </style>
        """
    )

    with ui.row().classes("w-full no-wrap").style(
        "height:100vh; margin:0; gap:0;"
    ):
        # ---------------- LEFT: Customer Store ----------------
        with ui.column().style(
            "width:60%; height:100vh; overflow-y:auto; padding:20px;"
            "background:#ffffff; box-sizing:border-box;"
        ):
            customer.build_customer_store(GLOBAL_REFRESH_SIGNAL)

        # ---------------- Divider ----------------
        ui.element("div").style(
            "width:4px; height:100vh; background:linear-gradient(180deg,#1a56db,#e02424);"
        )

        # ---------------- RIGHT: Admin Dashboard ----------------
        with ui.column().style(
            "width:40%; height:100vh; overflow-y:auto; padding:20px;"
            "background:#fafafa; box-sizing:border-box;"
        ):
            admin.build_admin_dashboard(GLOBAL_REFRESH_SIGNAL)


bootstrap_data()

if __name__ in {"__main__", "__mp_main__"}:
    ui.run(
        title="HMart - Electronics Retail Management System",
        port=8080,
        reload=False,
        show=False,
    )
