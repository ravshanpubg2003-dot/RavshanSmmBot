
import os
import httpx

from telegram import (
    Update,
    ReplyKeyboardMarkup,
    InlineKeyboardButton,
    InlineKeyboardMarkup
)

from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ConversationHandler,
    ContextTypes,
    filters
)

BOT_TOKEN = os.getenv("BOT_TOKEN")
API_KEY = os.getenv("TOPSMM_API_KEY")
API_URL = "https://topsmm.uz/api/v2"

LINK, QUANTITY = range(2)
PER_PAGE = 20


async def api_request(data):
    payload = {**data, "key": API_KEY}

    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(API_URL, data=payload)
        response.raise_for_status()
        return response.json()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    menu = [["🛍 Xizmatlar", "💰 Balans"]]

    await update.message.reply_text(
        "Assalomu alaykum! RavshanSMM botiga xush kelibsiz.",
        reply_markup=ReplyKeyboardMarkup(
            menu,
            resize_keyboard=True
        )
    )


async def balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        result = await api_request({"action": "balance"})

        await update.message.reply_text(
            f"💰 Balans: {result.get('balance', 'Noma’lum')} "
            f"{result.get('currency', '')}"
        )

    except Exception as e:
        await update.message.reply_text(
            f"Balans xatosi: {str(e)[:200]}"
        )


async def show_services_page(message, context, page=0):
    all_services = context.user_data.get("all_services", [])

    total = len(all_services)

    if total == 0:
        await message.reply_text("Xizmatlar topilmadi.")
        return

    total_pages = (total + PER_PAGE - 1) // PER_PAGE
    page = max(0, min(page, total_pages - 1))

    start_index = page * PER_PAGE
    end_index = min(start_index + PER_PAGE, total)

    buttons = []

    for item in all_services[start_index:end_index]:
        service_id = str(item["service"])
        name = str(item.get("name", "Xizmat"))[:35]

        buttons.append([
            InlineKeyboardButton(
                f"{name} | ID: {service_id}",
                callback_data=f"service:{service_id}"
            )
        ])

    navigation = []

    if page > 0:
        navigation.append(
            InlineKeyboardButton(
                "⬅️ Oldingi",
                callback_data=f"services_page:{page-1}"
            )
        )

    if page < total_pages - 1:
        navigation.append(
            InlineKeyboardButton(
                "Keyingi ➡️",
                callback_data=f"services_page:{page+1}"
            )
        )

    if navigation:
        buttons.append(navigation)

    await message.reply_text(
        f"🛍 TOPSMM xizmatlari\n\n"
        f"Jami: {total} ta\n"
        f"Sahifa: {page+1}/{total_pages}\n"
        f"Xizmatlar: {start_index+1}–{end_index}",
        reply_markup=InlineKeyboardMarkup(buttons)
    )


async def services(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        result = await api_request({"action": "services"})

        if not isinstance(result, list) or not result:
            await update.message.reply_text(
                "Xizmatlar topilmadi yoki API javobi noto‘g‘ri."
            )
            return

        context.user_data["all_services"] = result

        context.user_data["services"] = {
            str(item["service"]): item
            for item in result
        }

        await show_services_page(
            update.message,
            context,
            0
        )

    except Exception as e:
        await update.message.reply_text(
            f"Xizmatlarni olishda xatolik: {str(e)[:200]}"
        )


async def change_services_page(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query
    await query.answer()

    page = int(query.data.split(":")[1])

    await show_services_page(
        query.message,
        context,
        page
    )


async def choose_service(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query
    await query.answer()

    service_id = query.data.split(":", 1)[1]

    item = context.user_data.get(
        "services", {}
    ).get(service_id)

    if not item:
        await query.message.reply_text(
            "Xizmat topilmadi. Xizmatlar ro‘yxatini qayta oching."
        )
        return ConversationHandler.END

    context.user_data["service_id"] = service_id

    await query.message.reply_text(
        f"Tanlangan xizmat: {item.get('name', 'Xizmat')}\n"
        f"Narxi: {item.get('rate', 'Noma’lum')}\n"
        f"Minimal: {item.get('min', '?')}\n"
        f"Maksimal: {item.get('max', '?')}\n\n"
        "Buyurtma uchun havolani yuboring:"
    )

    return LINK


async def get_link(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    context.user_data["link"] = update.message.text.strip()

    await update.message.reply_text(
        "Buyurtma miqdorini kiriting:"
    )

    return QUANTITY


async def get_quantity(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    try:
        quantity = int(update.message.text.strip())

        if quantity <= 0:
            raise ValueError

    except ValueError:
        await update.message.reply_text(
            "Miqdor musbat butun son bo‘lishi kerak."
        )
        return QUANTITY

    service_id = context.user_data["service_id"]
    item = context.user_data["services"][service_id]

    minimum = int(item.get("min", 1))
    maximum = int(item.get("max", 999999999))

    if quantity < minimum or quantity > maximum:
        await update.message.reply_text(
            f"Miqdor {minimum} dan {maximum} gacha bo‘lishi kerak."
        )
        return QUANTITY

    try:
        result = await api_request({
            "action": "add",
            "service": service_id,
            "link": context.user_data["link"],
            "quantity": quantity
        })

        if isinstance(result, dict) and "order" in result:
            await update.message.reply_text(
                f"✅ Buyurtma qabul qilindi!\n"
                f"Buyurtma ID: {result['order']}"
            )
        else:
            await update.message.reply_text(
                f"API javobi: {result}"
            )

    except Exception as e:
        await update.message.reply_text(
            f"Buyurtma xatosi: {str(e)[:200]}"
        )

    return ConversationHandler.END


async def cancel(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    await update.message.reply_text(
        "Buyurtma bekor qilindi."
    )

    return ConversationHandler.END


def main():
    if not BOT_TOKEN or not API_KEY:
        raise RuntimeError(
            "BOT_TOKEN yoki TOPSMM_API_KEY sozlanmagan!"
        )

    app = Application.builder().token(BOT_TOKEN).build()

    order_handler = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(
                choose_service,
                pattern=r"^service:"
            )
        ],
        states={
            LINK: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    get_link
                )
            ],
            QUANTITY: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    get_quantity
                )
            ]
        },
        fallbacks=[
            CommandHandler("cancel", cancel)
        ]
    )

    # ASOSIY HANDLERLAR
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("services", services))
    app.add_handler(CommandHandler("balance", balance))

    app.add_handler(
        MessageHandler(
            filters.Regex("^🛍 Xizmatlar$"),
            services
        )
    )

    app.add_handler(
        MessageHandler(
            filters.Regex("^💰 Balans$"),
            balance
        )
    )

    # SAHIFALARNI ALMASHTIRISH HANDLERI
    app.add_handler(
        CallbackQueryHandler(
            change_services_page,
            pattern=r"^services_page:"
        )
    )

    # BUYURTMA HANDLERI
    app.add_handler(order_handler)

    app.run_polling()


if __name__ == "__main__":
    main()
