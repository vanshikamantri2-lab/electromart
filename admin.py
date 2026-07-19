"""
ElectroMart - admin dashboard UI (NiceGUI + Plotly).

Pure presentation: every number comes from services.py. render_admin_dashboard()
builds the UI into whatever container is currently open (app.py opens the right
half of the split screen before calling it) and returns a refresh_all()
callable so app.py can force-update this panel when the customer side places
an order.
"""
from nicegui import ui
import plotly.graph_objects as go

import services


def render_admin_dashboard(on_product_updated=None):

    def _dark_layout(fig, height: int = 280):
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#e5e5e5"),
            margin=dict(l=30, r=20, t=10, b=30),
            height=height,
            showlegend=False,
        )
        fig.update_xaxes(gridcolor="#2a2a2a", zerolinecolor="#2a2a2a")
        fig.update_yaxes(gridcolor="#2a2a2a", zerolinecolor="#2a2a2a")
        return fig

    def _kpi_card(label: str, value: str, sub: str = None):
        with ui.card().classes(
            "bg-neutral-900 border border-neutral-800 rounded-2xl px-4 py-3 min-w-[150px]"
        ):
            ui.label(label).classes("text-xs uppercase tracking-wide text-gray-500")
            ui.label(value).classes("text-xl font-bold text-white")
            if sub:
                ui.label(sub).classes("text-xs text-gray-500")

    # ------------------------------------------------------------ refreshable sections
    @ui.refreshable
    def render_kpis():
        summary = services.dashboard_summary()
        with ui.row().classes("w-full gap-3 flex-wrap"):
            _kpi_card("Total Revenue", f"Rs {summary['total_revenue']:,.0f}")
            _kpi_card("Total Orders", f"{summary['total_orders']:,}")
            _kpi_card("Inventory Value", f"Rs {summary['inventory_value']:,.0f}")
            _kpi_card("Products", f"{summary['product_count']:,}")
            _kpi_card("Customers", f"{summary['customer_count']:,}")
            _kpi_card("Low Stock", f"{summary['low_stock_count']:,}", "<= 5 units")

    @ui.refreshable
    def render_charts():
        with ui.row().classes("w-full gap-3 flex-wrap"):
            with ui.card().classes(
                "bg-neutral-900 border border-neutral-800 rounded-2xl p-2 flex-grow min-w-[320px]"
            ):
                ui.label("Revenue (last 30 days)").classes(
                    "text-white text-sm font-semibold px-2 pt-1"
                )
                revenue_rows = services.revenue_last_n_days(30)
                fig = go.Figure()
                fig.add_trace(go.Scatter(
                    x=[r["day"] for r in revenue_rows],
                    y=[r["revenue"] for r in revenue_rows],
                    mode="lines+markers",
                    line=dict(color="#ffffff", width=2),
                    marker=dict(color="#ffffff", size=5),
                    fill="tozeroy",
                    fillcolor="rgba(255,255,255,0.08)",
                ))
                ui.plotly(_dark_layout(fig)).classes("w-full")

            with ui.card().classes(
                "bg-neutral-900 border border-neutral-800 rounded-2xl p-2 flex-grow min-w-[320px]"
            ):
                ui.label("Sales by Category").classes(
                    "text-white text-sm font-semibold px-2 pt-1"
                )
                cat_rows = services.sales_by_category()
                fig2 = go.Figure()
                fig2.add_trace(go.Bar(
                    x=[r["category"] for r in cat_rows],
                    y=[r["revenue"] for r in cat_rows],
                    marker=dict(color="#e5e5e5"),
                ))
                ui.plotly(_dark_layout(fig2)).classes("w-full")

    @ui.refreshable
    def render_table():
        ui.label("Inventory Management").classes("text-white text-lg font-semibold mt-2")
        products = services.all_products_for_admin()
        edits: dict[int, dict] = {}

        with ui.column().classes("w-full gap-2"):
            with ui.row().classes("w-full text-xs uppercase text-gray-500 px-3 gap-2"):
                ui.label("Product").classes("flex-grow")
                ui.label("Category").classes("w-32")
                ui.label("Price (Rs)").classes("w-28")
                ui.label("Stock").classes("w-24")
                ui.label("").classes("w-20")

            for p in products:
                edits[p["id"]] = {"price": p["price"], "stock": p["stock"]}

                with ui.row().classes(
                    "w-full items-center bg-neutral-900 border border-neutral-800 "
                    "rounded-xl px-3 py-2 gap-2"
                ):
                    ui.label(f"{p['name']} - {p['brand']}").classes(
                        "flex-grow text-white text-sm truncate"
                    )
                    ui.label(p["category"]).classes("w-32 text-gray-400 text-xs")

                    price_input = ui.number(value=p["price"], min=0, format="%.0f") \
                        .classes("w-28").props("dense outlined dark")
                    stock_input = ui.number(value=p["stock"], min=0, format="%.0f") \
                        .classes("w-24").props("dense outlined dark")

                    def make_field_handler(pid, field):
                        def _handler(e):
                            edits[pid][field] = e.value
                        return _handler

                    price_input.on_value_change(make_field_handler(p["id"], "price"))
                    stock_input.on_value_change(make_field_handler(p["id"], "stock"))

                    def make_save(pid):
                        def _save():
                            data = edits[pid]
                            try:
                                services.update_product(
                                    pid,
                                    price=float(data["price"] or 0),
                                    stock=int(data["stock"] or 0),
                                )
                                ui.notify("Saved", color="positive")
                                render_kpis.refresh()
                                render_charts.refresh()
                                if on_product_updated:
                                    on_product_updated()
                            except ValueError as ex:
                                ui.notify(str(ex), color="negative")
                        return _save

                    ui.button("Save", on_click=make_save(p["id"])) \
                        .props("unelevated dense") \
                        .classes("w-20 bg-white text-black font-semibold")

    # ------------------------------------------------------------ layout
    with ui.column().classes("w-full gap-4 p-4"):
        ui.label("Admin Dashboard").classes("text-2xl font-bold text-white")
        ui.label("ElectroMart - live store operations").classes("text-sm text-gray-400 -mt-3")

        render_kpis()
        render_charts()
        render_table()

    def refresh_all():
        render_kpis.refresh()
        render_charts.refresh()
        render_table.refresh()

    return refresh_all
