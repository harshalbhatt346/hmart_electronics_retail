"""
customer.py
-----------
Customer-facing storefront UI (left half of the screen).

Everything here is presentation/interaction logic only - all data access and
pricing math is delegated to services.py so this file stays focused on the
UI.
"""

from nicegui import ui

import services

PRIMARY_BLUE = "#1a56db"
ACCENT_RED = "#e02424"


def build_customer_store(refresh_signal: dict):
    """
    Builds the entire customer store column.
    `refresh_signal` is a small shared dict ({'tick': int}) that admin.py bumps
    whenever it changes product data, so the store can refresh immediately
    without waiting for its own poll timer.
    """

    # ---- per-client state (each browser tab gets its own closure) --------
    state = {
        "search": "",
        "category": "All",
        "cart": {},          # product_id -> quantity
        "last_seen_tick": refresh_signal["tick"],
    }

    ui.add_head_html(
        f"""
        <style>
            .hmart-badge-flash {{
                background:{ACCENT_RED}; color:white; font-size:11px;
                padding:2px 8px; border-radius:999px; font-weight:600;
            }}
            .hmart-badge-trend {{
                background:#f59e0b; color:white; font-size:11px;
                padding:2px 8px; border-radius:999px; font-weight:600;
            }}
            .hmart-badge-discount {{
                background:#fee2e2; color:{ACCENT_RED}; font-size:12px;
                padding:2px 8px; border-radius:6px; font-weight:700;
            }}
            .hmart-cat-chip {{
                border-radius:999px; padding:6px 14px; font-size:13px;
                cursor:pointer; border:1px solid #dbeafe; white-space:nowrap;
            }}
            .hmart-cat-chip-active {{
                background:{PRIMARY_BLUE}; color:white; border-color:{PRIMARY_BLUE};
            }}
            .hmart-product-card {{
                border:1px solid #e5e7eb; border-radius:12px; transition:box-shadow .15s;
            }}
            .hmart-product-card:hover {{
                box-shadow:0 6px 18px rgba(0,0,0,0.08);
            }}
        </style>
        """
    )

    # ---- header ------------------------------------------------------------
    with ui.row().classes("w-full items-center justify-between q-mb-md"):
        ui.label("HMart").classes("text-2xl font-bold").style(f"color:{PRIMARY_BLUE}")
        cart_badge = ui.badge("0 items").props("color=red")

    with ui.row().classes("w-full items-center gap-2 q-mb-sm"):
        search_input = (
            ui.input(placeholder="Search for laptops, brands and more…")
            .classes("flex-grow")
            .props("outlined dense clearable")
        )
        ui.icon("search").classes("text-lg").style(f"color:{PRIMARY_BLUE}")

    category_row = ui.row().classes("w-full gap-2 q-mb-md no-wrap").style(
        "overflow-x:auto; padding-bottom:4px;"
    )

    ui.separator()

    with ui.row().classes("w-full items-start gap-4 q-mt-md").style("align-items:flex-start;"):
        product_area = ui.column().classes("flex-grow")
        cart_panel = ui.column().style("width:300px; min-width:260px;")

    # ---------------------------------------------------------------------
    # Cart panel
    # ---------------------------------------------------------------------
    @ui.refreshable
    def render_cart_panel():
        with ui.card().classes("w-full").style(
            f"border-top:4px solid {PRIMARY_BLUE};"
        ):
            ui.label("🛒 Your Cart").classes("text-lg font-bold")

            if not state["cart"]:
                ui.label("Your cart is empty.").classes("text-sm text-gray-500 q-mt-sm")
                return

            all_products = {p["id"]: p for p in services.get_products()}
            grand_original = 0.0
            grand_final = 0.0
            grand_savings = 0.0

            for pid, qty in list(state["cart"].items()):
                product = all_products.get(pid)
                if not product:
                    continue

                class _Obj:
                    pass

                po = _Obj()
                po.price = product["price"]
                po.original_price = product["original_price"]
                breakdown = services.price_breakdown(po, qty)

                grand_original += breakdown["original_total"]
                grand_final += breakdown["final_total"]
                grand_savings += breakdown["savings"]

                with ui.row().classes("w-full items-center justify-between q-mt-sm"):
                    with ui.column().classes("gap-0"):
                        ui.label(product["name"]).classes("text-sm font-medium")
                        ui.label(f"Qty: {qty} × ₹{product['price']:,.0f}").classes(
                            "text-xs text-gray-500"
                        )
                        if breakdown["bulk_discount_percent"] > 0:
                            ui.label(
                                f"Bulk discount: {breakdown['bulk_discount_percent']:.0f}%"
                            ).classes("text-xs").style(f"color:{ACCENT_RED}")
                    ui.button(
                        icon="delete",
                        on_click=lambda pid=pid: remove_from_cart(pid),
                    ).props("flat dense color=red")

            ui.separator().classes("q-my-sm")
            with ui.column().classes("gap-1 w-full"):
                _price_row("Original Price", grand_original)
                _price_row("Discount / Savings", -grand_savings, color=ACCENT_RED)
                ui.separator()
                _price_row("Final Price", grand_final, bold=True, color=PRIMARY_BLUE)

            ui.button(
                "Place Order", icon="shopping_cart_checkout", on_click=place_order
            ).classes("w-full q-mt-md").style(
                f"background:{PRIMARY_BLUE}; color:white;"
            )

    def _price_row(label_text, value, bold=False, color=None):
        with ui.row().classes("w-full items-center justify-between"):
            ui.label(label_text).classes("text-sm" + (" font-bold" if bold else ""))
            style = f"color:{color};" if color else ""
            ui.label(f"₹{value:,.0f}").classes(
                "text-sm" + (" font-bold" if bold else "")
            ).style(style)

    def update_cart_badge():
        total_items = sum(state["cart"].values())
        cart_badge.set_text(f"{total_items} item{'s' if total_items != 1 else ''}")

    def add_to_cart(product_id: int, qty: int):
        if qty <= 0:
            return
        state["cart"][product_id] = state["cart"].get(product_id, 0) + qty
        update_cart_badge()
        render_cart_panel.refresh()
        ui.notify("Added to cart", type="positive", position="top")

    def remove_from_cart(product_id: int):
        state["cart"].pop(product_id, None)
        update_cart_badge()
        render_cart_panel.refresh()

    def place_order():
        if not state["cart"]:
            ui.notify("Your cart is empty", type="warning")
            return
        try:
            summary = services.create_order(state["cart"], customer_name="Guest")
        except ValueError as exc:
            ui.notify(str(exc), type="negative")
            return

        ui.notify(
            f"Order #{summary['order_id']} placed! You saved ₹{summary['savings']:,.0f}",
            type="positive",
            position="top",
        )
        state["cart"] = {}
        update_cart_badge()
        render_cart_panel.refresh()
        render_products.refresh()  # stock changed

    # ---------------------------------------------------------------------
    # Category chips
    # ---------------------------------------------------------------------
    def set_category(name):
        state["category"] = name
        render_categories.refresh()
        render_products.refresh()

    @ui.refreshable
    def render_categories():
        category_row.clear()
        with category_row:
            names = ["All"] + [c.name for c in services.get_categories()]
            for name in names:
                is_active = name == state["category"]
                classes = "hmart-cat-chip" + (
                    " hmart-cat-chip-active" if is_active else ""
                )
                ui.label(name).classes(classes).on(
                    "click", lambda n=name: set_category(n)
                )

    with category_row:
        pass
    render_categories()

    # ---------------------------------------------------------------------
    # Search
    # ---------------------------------------------------------------------
    def on_search_change(e):
        state["search"] = e.value or ""
        render_products.refresh()

    search_input.on("update:model-value", on_search_change)

    # ---------------------------------------------------------------------
    # Product grid
    # ---------------------------------------------------------------------
    def render_product_card(product: dict):
        qty_state = {"value": 1}

        with ui.card().classes("hmart-product-card").style(
            "width:220px; padding:12px;"
        ):
            with ui.row().classes("w-full justify-between items-start no-wrap"):
                ui.label(product["icon"]).style("font-size:42px; line-height:1;")
                with ui.column().classes("gap-1 items-end"):
                    if product["is_flash_sale"]:
                        ui.label("FLASH SALE").classes("hmart-badge-flash")
                    if product["is_trending"]:
                        ui.label("TRENDING").classes("hmart-badge-trend")

            ui.label(product["name"]).classes("text-sm font-semibold q-mt-sm").style(
                "min-height:40px;"
            )
            ui.label(product["brand"]).classes("text-xs text-gray-500")

            with ui.row().classes("items-center gap-2 q-mt-xs"):
                ui.label(f"₹{product['price']:,.0f}").classes("text-base font-bold").style(
                    f"color:{PRIMARY_BLUE}"
                )
                if product["discount_percent"] > 0:
                    ui.label(f"₹{product['original_price']:,.0f}").classes(
                        "text-xs text-gray-400"
                    ).style("text-decoration:line-through;")
                    ui.label(f"{product['discount_percent']}% OFF").classes(
                        "hmart-badge-discount"
                    )

            # stock status
            status = product["stock_status"]
            if status == "out_of_stock":
                ui.label("Out of stock").classes("text-xs text-red-600 font-medium q-mt-xs")
            elif status == "low_stock":
                ui.label(f"Only {product['stock']} left!").classes(
                    "text-xs font-medium q-mt-xs"
                ).style("color:#f59e0b;")
            else:
                ui.label("In stock").classes("text-xs text-green-600 q-mt-xs")

            # bulk discount hint
            ui.label("Buy 10+ get 5% off · Buy 20+ get 10% off").classes(
                "text-[11px] text-gray-400 q-mt-xs"
            )

            disabled = status == "out_of_stock"

            with ui.row().classes("items-center w-full q-mt-sm gap-1 no-wrap"):
                qty_input = (
                    ui.number(value=1, min=1, max=max(1, product["stock"]))
                    .props("dense outlined")
                    .style("width:70px;")
                )

                def _sync_qty(e, qs=qty_state):
                    qs["value"] = int(e.value or 1)

                qty_input.on("update:model-value", _sync_qty)

                ui.button(
                    "Add to Cart",
                    icon="add_shopping_cart",
                    on_click=lambda pid=product["id"], qs=qty_state: add_to_cart(
                        pid, qs["value"]
                    ),
                ).props("dense").classes("flex-grow").style(
                    f"background:{ACCENT_RED if not disabled else '#d1d5db'}; color:white;"
                ).set_enabled(not disabled)

            # live price breakdown preview based on current qty box
            preview_label = ui.label("").classes("text-[11px] text-gray-500 q-mt-xs")

            def _update_preview(e=None, p=product, qs=qty_state, lbl=preview_label):
                class _Obj:
                    pass

                po = _Obj()
                po.price = p["price"]
                po.original_price = p["original_price"]
                bd = services.price_breakdown(po, qs["value"])
                lbl.set_text(
                    f"Total: ₹{bd['final_total']:,.0f}"
                    + (f" (save ₹{bd['savings']:,.0f})" if bd["savings"] > 0 else "")
                )

            qty_input.on("update:model-value", _update_preview)
            _update_preview()

    @ui.refreshable
    def render_products():
        product_area.clear()
        with product_area:
            products = services.get_products(
                category=state["category"], search=state["search"]
            )
            if not products:
                ui.label("No products match your search.").classes(
                    "text-gray-500 q-pa-md"
                )
                return
            with ui.row().classes("w-full gap-3 flex-wrap"):
                for product in products:
                    render_product_card(product)

    render_products()

    with cart_panel:
        render_cart_panel()

    # ---------------------------------------------------------------------
    # Live update: poll for admin-side changes (price/stock/discount edits)
    # ---------------------------------------------------------------------
    def poll_for_updates():
        if refresh_signal["tick"] != state["last_seen_tick"]:
            state["last_seen_tick"] = refresh_signal["tick"]
            render_products.refresh()
            render_cart_panel.refresh()

    ui.timer(2.0, poll_for_updates)
