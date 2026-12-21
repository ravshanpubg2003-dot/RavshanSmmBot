# RavshanSmmBot
Main.py

import os
import httpx
from telegram import (
    Update, ReplyKeyboardMarkup,
    InlineKeyboardButton, InlineKeyboardMarkup
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ConversationHandler,
    ContextTypes, filters
)

BOT_TOKEN = os.getenv("BOT_TOKEN")
API_KEY = os.getenv("TOPSMM_API_KEY")
API_URL = "https://topsmm.uz/api/v2"

LINK, QUANTITY = range(2)


async def api_request(data):
    data["key"] = API_KEY
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(API_URL, data=data)
        response.raise_for_status()
        return response.json()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    menu = [["🛍 Xizmatlar", "💰 Balans"]]
    await update.message.reply_text(
        "Assalomu alaykum! RavshanSMM botiga xush kelibsiz.",
        reply_markup=ReplyKeyboardMarkup(menu, resize_keyboard=True)
    )


async def balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        result = await api_request({"action": "balance"})
        await update.message.reply_text(
            f"💰 Balans: {result.get('balance', 'Noma’lum')} "
            f"{result.get('currency', '')}"
        )
    except Exception:
        await update.message.reply_text("Balansni olishda xatolik yuz berdi.")


async def services(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        result = await api_request({"action": "services"})

        if not isinstance(result, list) or not result:
            await update.message.reply_text("Xizmatlar topilmadi.")
            return

        context.user_data["services"] = {
            str(item["service"]): item for item in result
        }

        buttons = []
        for item in result[:30]:
            service_id = str(item["service"])
            name = str(item.get("name", "Xizmat"))[:35]
            buttons.append([
                InlineKeyboardButton(
                    f"{name} | ID: {service_id}",
                    callback_data=f"service:{service_id}"
                )
            ])

        await update.message.reply_text(
            f"Xizmatlar ro‘yxati (jami: {len(result)}). Tanlang:",
            reply_markup=InlineKeyboardMarkup(buttons)
        )

    except Exception as e:
        await update.message.reply_text(
            f"Xizmatlarni olishda xatolik: {str(e)[:200]}"
        )


async def choose_service(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    service_id = query.data.split(":", 1)[1]
    item = context.user_data.get("services", {}).get(service_id)

    if not item:
        await query.message.reply_text("Xizmat topilmadi. Qaytadan urinib ko‘ring.")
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


async def get_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["link"] = update.message.text.strip()
    await update.message.reply_text("Buyurtma miqdorini kiriting:")
    return QUANTITY


async def get_quantity(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        quantity = int(update.message.text.strip())
        if quantity <= 0:
            raise ValueError
    except ValueError:
        await update.message.reply_text("Miqdor faqat musbat son bo‘lishi kerak.")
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

        if "order" in result:
            await update.message.reply_text(
                f"✅ Buyurtma qabul qilindi!\nBuyurtma ID: {result['order']}"
            )
        else:
            await update.message.reply_text(
                f"Buyurtma xabari: {result}"
            )

    except Exception:
        await update.message.reply_text(
            "Buyurtma berishda xatolik yuz berdi. Keyinroq urinib ko‘ring."
        )

    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Buyurtma bekor qilindi.")
    return ConversationHandler.END


def main():
    if not BOT_TOKEN or not API_KEY:
        raise RuntimeError("BOT_TOKEN yoki TOPSMM_API_KEY sozlanmagan!")

    app = Application.builder().token(BOT_TOKEN).build()

    order_handler = ConversationHandler(
        entry_points=[CallbackQueryHandler(
            choose_service, pattern=r"^service:"
        )],
        states={
            LINK: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_link)],
            QUANTITY: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_quantity)]
        },
        fallbacks=[CommandHandler("cancel", cancel)]
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("services", services))
    app.add_handler(CommandHandler("balance", balance))
    app.add_handler(MessageHandler(filters.Regex("^🛍 Xizmatlar$"), services))
    app.add_handler(MessageHandler(filters.Regex("^💰 Balans$"), balance))
    app.add_handler(order_handler)

    app.run_polling()


if __name__ == "__main__":
    main()
