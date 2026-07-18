"""
admin.py
--------
Admin dashboard UI (right half of the screen).

Shows KPIs, a revenue line chart, a sales-by-category chart, and a product
management table where admins can edit price / stock / flash-sale /
trending and save. Saves call services.update_product() and then bump a
shared `refresh_signal` dict so the customer store (customer.py) picks up
the change on its next poll.
"""

import plotly.graph_objects as go
from nicegui import ui

import services

PRIMARY_BLUE = "#1a56db"
ACCENT_RED = "#e02424"


def build_admin_dashboard(refresh_signal: dict):
    ui.label("📊 HMart Admin Dashboard").classes("text-2xl font-bold").style(
        f"color:{ACCENT_RED}"
    )
    ui.label("Real-time overview of sales, inventory and catalogue").classes(
        "text-sm text-gray-500 q-mb-md"
    )

    kpi_row = ui.row().classes("w-full gap-3 flex-wrap q-mb-md")
    charts_row = ui.row().classes("w-full gap-3 q-mb-md items-stretch")
    ui.separator().classes("q-mb-md")
    ui.label("Product & Inventory Management").classes("text-lg font-bold q-mb-sm")
    table_container = ui.column().classes("w-full")

    # -----------------------------------------------------------------
    # KPI cards
    # -----------------------------------------------------------------
    def kpi_card(title, value_text, icon, color):
        with ui.card().classes("q-pa-md").style(
            f"min-width:170px; flex:1; border-left:4px solid {color};"
        ):
            with ui.row().classes("items-center gap-2"):
                ui.icon(icon).classes("text-2xl").style(f"color:{color}")
                with ui.column().classes("gap-0"):
                    ui.label(title).classes("text-xs text-gray-500")
                    label = ui.label(value_text).classes("text-lg font-bold")
        return label

    @ui.refreshable
    def render_kpis():
        kpi_row.clear()
        kpis = services.get_dashboard_kpis()
        with kpi_row:
            kpi_card(
                "Total Revenue",
                f"₹{kpis['total_revenue']:,.0f}",
                "payments",
                PRIMARY_BLUE,
            )
            kpi_card("Total Orders", f"{kpis['total_orders']:,}", "receipt_long", ACCENT_RED)
            kpi_card(
                "Inventory Value",
                f"₹{kpis['inventory_value']:,.0f}",
                "inventory_2",
                PRIMARY_BLUE,
            )
            kpi_card("Products", f"{kpis['products_count']:,}", "category", "#f59e0b")
            kpi_card("Customers", f"{kpis['customers_count']:,}", "groups", ACCENT_RED)

    render_kpis()

    # -----------------------------------------------------------------
    # Charts
    # -----------------------------------------------------------------
    @ui.refreshable
    def render_charts():
        charts_row.clear()
        with charts_row:
            with ui.card().classes("q-pa-sm").style("flex:1.3; min-width:340px;"):
                ui.label("Revenue (last 14 days)").classes("text-sm font-bold q-mb-xs")
                series = services.get_revenue_timeseries(days=14)
                fig = go.Figure()
                fig.add_trace(
                    go.Scatter(
                        x=[s["date"] for s in series],
                        y=[s["revenue"] for s in series],
                        mode="lines+markers",
                        line=dict(color=PRIMARY_BLUE, width=3),
                        fill="tozeroy",
                        fillcolor="rgba(26,86,219,0.08)",
                    )
                )
                fig.update_layout(
                    margin=dict(l=10, r=10, t=10, b=10),
                    height=260,
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    xaxis=dict(showgrid=False),
                    yaxis=dict(showgrid=True, gridcolor="#f0f0f0"),
                )
                ui.plotly(fig).classes("w-full")

            with ui.card().classes("q-pa-sm").style("flex:1; min-width:280px;"):
                ui.label("Sales by Category").classes("text-sm font-bold q-mb-xs")
                cat_sales = services.get_sales_by_category()
                fig2 = go.Figure()
                if cat_sales:
                    fig2.add_trace(
                        go.Bar(
                            x=[c["revenue"] for c in cat_sales],
                            y=[c["category"] for c in cat_sales],
                            orientation="h",
                            marker_color=ACCENT_RED,
                        )
                    )
                fig2.update_layout(
                    margin=dict(l=10, r=10, t=10, b=10),
                    height=260,
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    xaxis=dict(showgrid=True, gridcolor="#f0f0f0"),
                    yaxis=dict(autorange="reversed"),
                )
                ui.plotly(fig2).classes("w-full")

    render_charts()

    # -----------------------------------------------------------------
    # Product management table
    # -----------------------------------------------------------------
    columns = [
        {"name": "id", "label": "ID", "field": "id", "align": "left"},
        {"name": "name", "label": "Product", "field": "name", "align": "left"},
        {"name": "category", "label": "Category", "field": "category", "align": "left"},
        {"name": "brand", "label": "Brand", "field": "brand", "align": "left"},
        {"name": "price", "label": "Price (₹)", "field": "price", "align": "right"},
        {
            "name": "original_price",
            "label": "MRP (₹)",
            "field": "original_price",
            "align": "right",
        },
        {"name": "stock", "label": "Stock", "field": "stock", "align": "right"},
        {"name": "actions", "label": "Actions", "field": "actions", "align": "center"},
    ]

    def open_edit_dialog(product: dict):
        with ui.dialog() as dialog, ui.card().style("min-width:340px;"):
            ui.label(f"Edit: {product['name']}").classes("text-lg font-bold q-mb-sm")

            price_input = ui.number(
                label="Price (₹)", value=product["price"], min=0
            ).classes("w-full")
            mrp_input = ui.number(
                label="Original Price / MRP (₹)", value=product["original_price"], min=0
            ).classes("w-full")
            stock_input = ui.number(
                label="Stock Quantity", value=product["stock"], min=0
            ).classes("w-full")
            flash_switch = ui.switch("Flash Sale", value=product["is_flash_sale"])
            trending_switch = ui.switch("Trending", value=product["is_trending"])

            def save_changes():
                services.update_product(
                    product_id=product["id"],
                    price=price_input.value,
                    original_price=mrp_input.value,
                    stock=stock_input.value,
                    is_flash_sale=flash_switch.value,
                    is_trending=trending_switch.value,
                )
                refresh_signal["tick"] += 1  # notify customer store to refresh
                render_table.refresh()
                render_kpis.refresh()
                render_charts.refresh()
                ui.notify("Product updated", type="positive")
                dialog.close()

            with ui.row().classes("w-full justify-end gap-2 q-mt-md"):
                ui.button("Cancel", on_click=dialog.close).props("flat")
                ui.button("Save", on_click=save_changes).style(
                    f"background:{PRIMARY_BLUE}; color:white;"
                )

        dialog.open()

    @ui.refreshable
    def render_table():
        table_container.clear()
        products = services.get_all_products_admin()
        with table_container:
            table = ui.table(columns=columns, rows=products, row_key="id").classes(
                "w-full"
            )
            table.add_slot(
                "body-cell-actions",
                r'''
                <q-td :props="props">
                    <q-btn dense flat icon="edit" color="primary"
                        @click="() => $parent.$emit('edit-row', props.row)" />
                </q-td>
                ''',
            )

            def handle_edit(e):
                open_edit_dialog(e.args)

            table.on("edit-row", handle_edit)

    render_table()

    # -----------------------------------------------------------------
    # Periodic refresh so new customer orders show up automatically
    # -----------------------------------------------------------------
    def poll_for_new_orders():
        render_kpis.refresh()
        render_charts.refresh()
        render_table.refresh()

    ui.timer(5.0, poll_for_new_orders)
