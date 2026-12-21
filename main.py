
async def services(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        result = await api_request({"action": "services"})

        if not isinstance(result, list) or not result:
            await update.message.reply_text("Xizmatlar topilmadi.")
            return

        # API dan kelgan barcha xizmatlarni saqlash
        all_services = result

        context.user_data["all_services"] = all_services
        context.user_data["services"] = {
            str(item["service"]): item for item in all_services
        }

        await show_services_page(update.message, context, 0)

    except Exception as e:
        await update.message.reply_text(
            f"Xatolik: {str(e)[:200]}"
        )


async def show_services_page(message, context, page=0):
    all_services = context.user_data.get("all_services", [])

    per_page = 20
    total = len(all_services)

    if total == 0:
        await message.reply_text("Xizmatlar mavjud emas.")
        return

    total_pages = (total + per_page - 1) // per_page
    page = max(0, min(page, total_pages - 1))

    start = page * per_page
    end = min(start + per_page, total)

    buttons = []

    for item in all_services[start:end]:
        service_id = str(item["service"])
        name = str(item.get("name", "Xizmat"))[:35]

        buttons.append([
            InlineKeyboardButton(
                f"{name} | ID: {service_id}",
                callback_data=f"service:{service_id}"
            )
        ])

    nav = []

    if page > 0:
        nav.append(InlineKeyboardButton(
            "⬅️ Oldingi",
            callback_data=f"services_page:{page-1}"
        ))

    if page < total_pages - 1:
        nav.append(InlineKeyboardButton(
            "Keyingi ➡️",
            callback_data=f"services_page:{page+1}"
        ))

    if nav:
        buttons.append(nav)

    await message.reply_text(
        f"🛍 Barcha TOPSMM xizmatlari\n\n"
        f"Jami: {total} ta\n"
        f"Sahifa: {page+1}/{total_pages}\n"
        f"Xizmatlar: {start+1}–{end}",
        reply_markup=InlineKeyboardMarkup(buttons)
    )


async def change_services_page(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query
    await query.answer()

    page = int(query.data.split(":")[1])

    await show_services_page(query.message, context, page)
app.add_handler(CallbackQueryHandler(
    change_services_page,
    pattern=r"^services_page:"
))
