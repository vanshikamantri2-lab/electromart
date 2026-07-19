"""
ElectroMart - main application entry point.

Run with: python app.py
Opens at http://127.0.0.1:8080
"""
from nicegui import ui

from admin import render_admin_dashboard
from customer import render_customer_store
from database import init_db

init_db()


@ui.page("/")
def main_page():
    ui.dark_mode(True)

    # ------------------------------------------------------ premium black/white theme
    ui.add_head_html("""
    <style>
      html, body { background: #000000 !important; }
      .nicegui-content { background: #000000; }
      ::-webkit-scrollbar { width: 8px; height: 8px; }
      ::-webkit-scrollbar-track { background: #0a0a0a; }
      ::-webkit-scrollbar-thumb { background: #333333; border-radius: 4px; }
      ::-webkit-scrollbar-thumb:hover { background: #555555; }
      * { scrollbar-color: #333333 #0a0a0a; }
    </style>
    """)
    ui.colors(primary="#ffffff", secondary="#a3a3a3", positive="#22c55e", negative="#ef4444")

    refresh_customer = None
    refresh_admin = None

    with ui.header().classes("bg-black border-b border-neutral-800 items-center px-4 h-16"):
        ui.label("ElectroMart").classes("text-white text-xl font-bold tracking-widest")
        ui.label("PREMIUM ELECTRONICS").classes("text-gray-500 text-[10px] tracking-[0.3em] -ml-2 mt-2 hidden sm:block")
        ui.space()
        ui.label("Retail Management System").classes("text-gray-400 text-sm hidden sm:block")

    with ui.row().classes("w-full h-[calc(100vh-64px)] gap-0 no-wrap m-0"):
        # ---------------------------------------------------- left: customer store
        with ui.column().classes(
            "h-full overflow-y-auto bg-black border-r border-neutral-800 flex-1 gap-0"
        ).style("min-width:0;"):
            refresh_customer = render_customer_store(
                on_cart_change=lambda: refresh_admin and refresh_admin()
            )

        # ---------------------------------------------------- right: admin dashboard
        with ui.column().classes(
            "h-full overflow-y-auto bg-black flex-1 gap-0"
        ).style("min-width:0;"):
            refresh_admin = render_admin_dashboard(
                on_product_updated=lambda: refresh_customer and refresh_customer()
            )


ui.run(title="ElectroMart", dark=True, reload=False, port=8080, show=True)
