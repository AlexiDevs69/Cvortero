import os
import json
import random
import asyncio
import aiohttp
from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, WebAppInfo, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import CommandStart, Command
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
PORT = int(os.getenv("PORT", 8000))
PUBLIC_URL = os.getenv("PUBLIC_URL", f"http://localhost:{PORT}")

# ==================== Deck ====================
DECK = [
    {"emoji": "☀️", "name": "The Sun", "meaning": "Success and joy illuminate your path"},
    {"emoji": "🌙", "name": "The Moon", "meaning": "Trust your intuition through uncertainty"},
    {"emoji": "⭐", "name": "The Star", "meaning": "Hope and renewal guide your way"},
    {"emoji": "⚡", "name": "The Tower", "meaning": "Sudden change clears the old"},
    {"emoji": "🔮", "name": "The Magician", "meaning": "You have all the tools you need"},
    {"emoji": "💀", "name": "Death", "meaning": "Transformation brings rebirth"},
    {"emoji": "🌹", "name": "The Lovers", "meaning": "Union and choice define your path"},
    {"emoji": "🎡", "name": "The Wheel", "meaning": "Fortune turns in your favor"},
    {"emoji": "🌍", "name": "The World", "meaning": "Completion and wholeness achieved"},
    {"emoji": "🗡️", "name": "The Sword", "meaning": "Truth cuts through illusion"},
    {"emoji": "👁️", "name": "The Seer", "meaning": "Vision beyond the veil"},
    {"emoji": "🌊", "name": "The Depths", "meaning": "Emotions run deep and true"},
    {"emoji": "🔥", "name": "The Flame", "meaning": "Passion ignites your soul"},
    {"emoji": "🌿", "name": "The Fool", "meaning": "New beginnings await the brave"},
    {"emoji": "👑", "name": "The Emperor", "meaning": "Authority and structure bring order"},
    {"emoji": "⚖️", "name": "Justice", "meaning": "Balance and fairness prevail"},
    {"emoji": "🦋", "name": "Transformation", "meaning": "Change brings beauty"},
    {"emoji": "🌺", "name": "The Empress", "meaning": "Abundance and nurturing surround you"},
    {"emoji": "🎭", "name": "The Jester", "meaning": "Laughter heals what sorrow cannot"},
    {"emoji": "🕯️", "name": "The Hermit", "meaning": "Solitude brings wisdom"},
    {"emoji": "🌈", "name": "Temperance", "meaning": "Balance flows through moderation"},
    {"emoji": "👿", "name": "The Devil", "meaning": "Break the chains that bind you"},
]

# ==================== Groq AI ====================
async def generate_prediction(question: str, cards: list) -> str:
    """Генеруємо передбачення через Groq API"""

    cards_desc = "\n".join([
        f"- {pos}: {card['name']} ({card['meaning']})"
        for pos, card in zip(["Past", "Present", "Future"], cards)
    ])

    prompt = f"""You are a mystical oracle reader with centuries of wisdom. 
A seeker has asked: "{question}"

The cards drawn are:
{cards_desc}

Write a mystical, atmospheric prediction (3-4 sentences) that:
- Weaves all three cards together into one narrative
- Directly addresses their question
- Uses poetic, mystical language
- Feels personal and meaningful
- Does NOT mention card names explicitly — speak of their energies

Write only the prediction text, nothing else."""

    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": "llama3-8b-8192",
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 200,
        "temperature": 0.9
    }

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers=headers,
                json=payload
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return data["choices"][0]["message"]["content"].strip()
                else:
                    return fallback_prediction(cards)
    except Exception as e:
        print(f"Groq error: {e}")
        return fallback_prediction(cards)


def fallback_prediction(cards: list) -> str:
    """Запасне передбачення якщо Groq недоступний"""
    return (
        f"The veil of fate parts to reveal your destiny. "
        f"In the past, {cards[0]['name'].lower()} energies shaped your journey — {cards[0]['meaning'].lower()}. "
        f"Now in the present, {cards[1]['name'].lower()} guides your steps — {cards[1]['meaning'].lower()}. "
        f"And in the future, {cards[2]['name'].lower()} awaits — {cards[2]['meaning'].lower()}. "
        f"The threads align to weave your path forward."
    )

# ==================== HTML ====================
def get_html():
    if os.path.exists("index.html"):
        with open("index.html", encoding="utf-8") as f:
            return f.read()
    return "<h1>Put index.html next to bot.py</h1>"

# ==================== Web routes ====================
async def handle_index(request):
    return web.Response(text=get_html(), content_type="text/html", charset="utf-8")


async def handle_reading(request):
    """POST /reading { user_id, question }"""
    try:
        body = await request.json()
        user_id = body.get("user_id", "anonymous")
        question = body.get("question", "What do the cards hold for me?")

        # Вибираємо 3 рандомні карти
        cards = random.sample(DECK, 3)

        # Генеруємо передбачення через Groq
        prediction = await generate_prediction(question, cards)

        return web.Response(
            text=json.dumps({
                "cards": cards,
                "prediction": prediction
            }, ensure_ascii=False),
            content_type="application/json"
        )

    except Exception as e:
        print(f"Reading error: {e}")
        return web.Response(
            text=json.dumps({"error": str(e)}),
            status=500,
            content_type="application/json"
        )


async def handle_health(request):
    return web.Response(
        text=json.dumps({"status": "ok"}),
        content_type="application/json"
    )


# ==================== CORS ====================
@web.middleware
async def cors_middleware(request, handler):
    if request.method == "OPTIONS":
        return web.Response(headers={
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type"
        })
    response = await handler(request)
    response.headers["Access-Control-Allow-Origin"] = "*"
    return response


# ==================== Telegram Bot ====================
bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)
dp = Dispatcher()


def get_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="🔮 Відкрити Оракул",
            web_app=WebAppInfo(url=f"{PUBLIC_URL}/")
        )]
    ])


@dp.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(
        "✦ <b>Ласкаво просимо до Оракулу</b> ✦\n\n"
        "Карти чекають твого питання...\n"
        "Натисни кнопку нижче щоб відкрити Оракул 👇",
        reply_markup=get_keyboard()
    )


@dp.message(Command("oracle"))
async def cmd_oracle(message: Message):
    await message.answer(
        "🔮 Оракул готовий відповісти...",
        reply_markup=get_keyboard()
    )


@dp.message(F.web_app_data)
async def handle_webapp_data(message: Message):
    data = message.web_app_data.data
    await message.answer(f"🌙 Карти відкрили: <b>{data}</b>")


# ==================== Main ====================
async def main():
    app = web.Application(middlewares=[cors_middleware])
    app.router.add_get("/", handle_index)
    app.router.add_post("/reading", handle_reading)
    app.router.add_get("/health", handle_health)
    app.router.add_route("OPTIONS", "/reading", handle_reading)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()

    print(f"✅ Сервер запущено на порту {PORT}")
    print(f"🌐 URL: {PUBLIC_URL}/")
    print(f"🤖 Бот запускається...")

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())