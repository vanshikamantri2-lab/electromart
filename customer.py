"""
ElectroMart - customer storefront UI (NiceGUI).

Pure presentation: every number and calculation comes from services.py.
render_customer_store() builds the UI into whatever container is currently
open (app.py opens the left half of the split screen before calling it) and
returns a refresh() callable so app.py can force-update this panel when the
admin side changes stock/price.
"""
from nicegui import ui

import services

CATEGORY_ALL = "All"


def render_customer_store(on_cart_change=None):
    state = {"search": "", "category": CATEGORY_ALL, "cart": {}}  # product_id -> qty
    categories = [CATEGORY_ALL] + services.list_categories()

    # ------------------------------------------------------------ actions
    def add_to_cart(product_id: int, qty: int):
        qty = max(1, qty)
        product = services.get_product(product_id)
        if not product:
            return
        if qty > product["stock"]:
            ui.notify(f"Only {product['stock']} left in stock", color="warning")
            return
        state["cart"][product_id] = state["cart"].get(product_id, 0) + qty
        render_cart_summary.refresh()
        ui.notify(f"Added {product['name']} to cart", color="positive")

    def checkout():
        if not state["cart"]:
            ui.notify("Your cart is empty", color="warning")
            return
        receipts, errors = [], []
        for pid, qty in list(state["cart"].items()):
            try:
                receipts.append(services.place_order(pid, qty))
            except ValueError as e:
                errors.append(str(e))
        state["cart"].clear()
        render_cart_summary.refresh()
        render_grid.refresh()
        if on_cart_change:
            on_cart_change()
        if receipts:
            spent = sum(r["final_total"] for r in receipts)
            ui.notify(f"Order placed! Rs {spent:,.0f} charged.", color="positive")
        for err in errors:
            ui.notify(err, color="negative")

    def on_search(e):
        state["search"] = e.value or ""
        render_grid.refresh()

    def on_category(e):
        state["category"] = e.value or CATEGORY_ALL
        render_grid.refresh()

    # ------------------------------------------------------------ product card
    def build_product_card(product: dict):
        with ui.card().tight().classes(
            "w-72 bg-neutral-900 border border-neutral-800 rounded-2xl overflow-hidden "
            "hover:border-neutral-500 transition-colors"
        ):
            with ui.element("div").classes("relative"):
                ui.image(product["image_url"]).classes("w-full h-40 object-cover")
                with ui.row().classes("absolute top-2 left-2 gap-1"):
                    if product["is_flash_sale"]:
                        ui.badge("FLASH SALE").classes("bg-white text-black font-bold")
                    if product["is_trending"]:
                        ui.badge("TRENDING").classes("bg-neutral-700 text-white font-bold")
                if product["stock"] == 0:
                    ui.badge("OUT OF STOCK").classes(
                        "absolute top-2 right-2 bg-red-600 text-white font-bold"
                    )
                elif product["discount_percent"] > 0:
                    ui.badge(f"-{product['discount_percent']:.0f}%").classes(
                        "absolute top-2 right-2 bg-emerald-500 text-black font-bold"
                    )

            with ui.column().classes("p-3 gap-1 w-full"):
                ui.label(product["category"]).classes(
                    "text-[11px] uppercase tracking-wide text-gray-500"
                )
                ui.label(product["name"]).classes("text-white font-semibold leading-tight")
                ui.label(product["brand"]).classes("text-gray-400 text-xs")

                with ui.row().classes("items-baseline gap-2"):
                    ui.label(f"Rs {product['price']:,.0f}").classes("text-white text-lg font-bold")
                    if product["original_price"] > product["price"]:
                        ui.label(f"Rs {product['original_price']:,.0f}").classes(
                            "text-gray-500 text-sm line-through"
                        )

                stock_note = ""
                if 0 < product["stock"] <= 10:
                    stock_note = f" ({product['stock']} left)"
                ui.label(
                    f"* {product['rating']} - "
                    + ("In stock" if product["stock"] > 0 else "Out of stock")
                    + stock_note
                ).classes("text-xs text-gray-400")

                breakdown_label = ui.label().classes("text-xs text-emerald-400")
                max_qty = max(product["stock"], 1)

                with ui.row().classes("items-center gap-2 mt-1"):
                    ui.button("-", on_click=lambda: dec()).props("dense flat").classes("text-white w-8")
                    qty_input = ui.number(value=1, min=1, max=max_qty, format="%.0f") \
                        .classes("w-14 text-center") \
                        .props("dense borderless dark")
                    ui.button("+", on_click=lambda: inc()).props("dense flat").classes("text-white w-8")

                def refresh_breakdown():
                    qty = int(qty_input.value or 1)
                    b = services.price_breakdown(product["price"], product["original_price"], qty)
                    if b.quantity_discount_pct > 0:
                        breakdown_label.set_text(
                            f"Qty discount {b.quantity_discount_pct:.0f}% -> "
                            f"Rs {b.final_total:,.0f} (save Rs {b.savings:,.0f})"
                        )
                    else:
                        breakdown_label.set_text(f"Total Rs {b.final_total:,.0f}")

                def dec():
                    qty_input.value = max(1, int(qty_input.value or 1) - 1)
                    refresh_breakdown()

                def inc():
                    qty_input.value = min(max_qty, int(qty_input.value or 1) + 1)
                    refresh_breakdown()

                qty_input.on_value_change(lambda e: refresh_breakdown())
                refresh_breakdown()

                add_btn = ui.button(
                    "Add to Cart",
                    on_click=lambda p=product: add_to_cart(p["id"], int(qty_input.value or 1)),
                ).classes("w-full mt-2 bg-white text-black font-semibold rounded-lg")
                add_btn.props("unelevated" + (" disable" if product["stock"] == 0 else ""))

    # ------------------------------------------------------------ refreshable sections
    @ui.refreshable
    def render_cart_summary():
        with ui.row().classes(
            "w-full items-center justify-between bg-neutral-900 border border-neutral-700 "
            "rounded-xl px-4 py-3"
        ):
            total_items = sum(state["cart"].values())
            if total_items == 0:
                ui.label("Your cart is empty").classes("text-gray-400 text-sm")
                ui.element("div")
            else:
                total_final = 0.0
                total_savings = 0.0
                for pid, qty in state["cart"].items():
                    product = services.get_product(pid)
                    if not product:
                        continue
                    b = services.price_breakdown(product["price"], product["original_price"], qty)
                    total_final += b.final_total
                    total_savings += b.savings
                with ui.column().classes("gap-0"):
                    ui.label(f"Cart: {total_items} item(s) - Rs {total_final:,.0f}").classes(
                        "text-white font-semibold"
                    )
                    ui.label(f"You save Rs {total_savings:,.0f}").classes(
                        "text-emerald-400 text-xs"
                    )
                ui.button("Checkout", on_click=checkout).props("unelevated dense").classes(
                    "bg-white text-black font-semibold"
                )

    @ui.refreshable
    def render_grid():
        products = services.list_products(state["search"], state["category"])
        with ui.column().classes("w-full gap-3"):
            if not products:
                ui.label("No products match your search.").classes("text-gray-400")
            else:
                with ui.row().classes("gap-4 flex-wrap"):
                    for product in products:
                        build_product_card(product)

    # ------------------------------------------------------------ layout
    with ui.column().classes("w-full gap-4 p-4"):
        ui.label("ElectroMart Store").classes("text-2xl font-bold tracking-wide text-white")
        ui.label("Electronics for every budget, every day.").classes("text-sm text-gray-400 -mt-3")

        with ui.row().classes("w-full gap-3 items-center"):
            ui.input(placeholder="Search products or brands...", on_change=on_search) \
                .classes("flex-grow bg-neutral-900 text-white rounded-lg") \
                .props("dark outlined dense clearable")
            ui.select(categories, value=CATEGORY_ALL, on_change=on_category) \
                .classes("w-56 bg-neutral-900 text-white rounded-lg") \
                .props("dark outlined dense")

        render_cart_summary()
        render_grid()

    return render_grid.refresh
