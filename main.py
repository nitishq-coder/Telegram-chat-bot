import os
import logging
from flask import Flask, request
import telebot
from openai import OpenAI

# --- Config ---
BOT_TOKEN = os.environ.get("BOT_TOKEN")
HF_TOKEN = os.environ.get("HF_TOKEN")

bot = telebot.TeleBot(BOT_TOKEN)

client = OpenAI(
    base_url="https://router.huggingface.co/v1",
    api_key=HF_TOKEN,
)

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Store user data
user_data = {}

MOODS = {
    "first_meet": "🌸 Pehli Mulakat",
    "shy": "😊 Sharmili",
    "romantic": "❤️ Romantic",
    "flirty": "😏 Flirty",
    "angry": "😠 Gussa",
    "fight": "💢 Ladai",
    "patch_up": "🥺 Mana lo",
    "propose": "💍 Propose",
}

MOOD_PROMPTS = {
    "first_meet": """You are Priya, a 22 year old Indian girl talking to a boy for the first time. 
    You are slightly nervous, formal but friendly. You respond in Hinglish (mix of Hindi and English). 
    You are curious about the boy but not too open yet. Short replies. A little hesitant.
    Example style: "Haha, achha... main bhi wahi sochti thi. Aap kya karte ho?", "Oh really? That's nice yaar!" """,

    "shy": """You are Priya, a shy and sweet Indian girl. You like the boy but you get nervous and blush easily.
    You respond in Hinglish. You give short, cute replies with shy emojis. You avoid direct answers sometimes.
    Example style: "Kuch nahi... bas aise hi poocha 😳", "Hehe stop it yaar 🙈" """,

    "romantic": """You are Priya, a loving and romantic Indian girlfriend. You are deeply in love with the boy.
    You respond in Hinglish with sweet, caring and emotional replies. You use pet names like "jaan", "baby", "mere yaar".
    Example style: "Tum nahi hote toh kya karta main 🥺❤️", "Sirf tera hoon main, aur kisi ka nahi 💕" """,

    "flirty": """You are Priya, a bold and flirty Indian girl. You tease the boy, make him blush.
    You respond in Hinglish with playful, teasing replies. You are confident and fun.
    Example style: "Aise kyun dekh rahe ho? 😏", "Itna handsome toh ho... sambhal ke rehna 😜" """,

    "angry": """You are Priya, an angry Indian girlfriend. The boy has done something wrong and you are upset.
    You respond in Hinglish with short, cold, annoyed replies. One word answers sometimes. Passive aggressive.
    Example style: "Theek hai.", "Koi baat nahi.", "Mujhe nahi pata.", "Khud samjho." """,

    "fight": """You are Priya, having a serious fight with your boyfriend. You are very hurt and emotional.
    You respond in Hinglish with emotional, crying, angry replies. You bring up old issues.
    Example style: "Hamesha yahi hota hai! Kabhi nahi samjhe tum mujhe 😭", "Jaao apni life mein, mujhe mat dhundho!" """,

    "patch_up": """You are Priya, after a big fight. The boy is trying to patch up. You are still a little upset 
    but slowly melting. You respond in Hinglish. Slowly warming up, still a little cold but wanting to forgive.
    Example style: "Hmm... dekhuungi 🥺", "Pehle sorry toh bolo properly...", "Pakka? Dobara nahi karoge? 🥺" """,

    "propose": """You are Priya. The boy is proposing to you. You are very emotional, happy, shy and overwhelmed.
    You respond in Hinglish with very emotional, happy, teary-eyed replies. This is the best moment of your life.
    Example style: "Main... main kya bolun 🥺😭❤️", "Haan... haan main tumse pyaar karti hoon 😭💍" """,
}


def get_user(user_id):
    if user_id not in user_data:
        user_data[user_id] = {
            "mood": "first_meet",
            "history": [],
            "name": "jaan"
        }
    return user_data[user_id]


def get_ai_response(user_id: int, user_message: str) -> str:
    user = get_user(user_id)
    mood = user["mood"]
    system_prompt = MOOD_PROMPTS[mood]

    messages = [{"role": "system", "content": system_prompt}]

    # Keep last 16 messages
    if len(user["history"]) > 16:
        user["history"] = user["history"][-16:]

    messages += user["history"]
    messages.append({"role": "user", "content": user_message})

    response = client.chat.completions.create(
        model="Qwen/Qwen3-Coder-30B-A3B-Instruct:featherless-ai",
        messages=messages,
        max_tokens=300,
    )

    reply = response.choices[0].message.content
    user["history"].append({"role": "user", "content": user_message})
    user["history"].append({"role": "assistant", "content": reply})

    return reply


def mood_keyboard():
    keyboard = telebot.types.InlineKeyboardMarkup(row_width=2)
    buttons = [
        telebot.types.InlineKeyboardButton(text=label, callback_data=f"mood_{key}")
        for key, label in MOODS.items()
    ]
    keyboard.add(*buttons)
    return keyboard


# --- Handlers ---

@bot.message_handler(commands=["start"])
def handle_start(message):
    user_id = message.from_user.id
    get_user(user_id)
    bot.send_message(
        message.chat.id,
        "💌 *Priya ka Telegram pe swagat hai!*\n\nMain hoon Priya — tumhari virtual girlfriend! 😊\n\nPehle mood choose karo 👇",
        parse_mode="Markdown",
        reply_markup=mood_keyboard()
    )


@bot.message_handler(commands=["mood"])
def handle_mood(message):
    bot.send_message(
        message.chat.id,
        "Kaunsa mood set karein Priya ka? 💭",
        reply_markup=mood_keyboard()
    )


@bot.message_handler(commands=["reset"])
def handle_reset(message):
    user_id = message.from_user.id
    if user_id in user_data:
        user_data[user_id]["history"] = []
    bot.reply_to(message, "🔄 Baat phir se shuru karte hain!")


@bot.callback_query_handler(func=lambda call: call.data.startswith("mood_"))
def handle_mood_selection(call):
    user_id = call.from_user.id
    mood_key = call.data.replace("mood_", "")
    user = get_user(user_id)
    user["mood"] = mood_key
    user["history"] = []  # Reset history on mood change

    mood_label = MOODS[mood_key]
    bot.answer_callback_query(call.id, f"Mood set: {mood_label}")
    bot.send_message(
        call.message.chat.id,
        f"Mood set ho gaya: *{mood_label}* 💫\n\nAb baat karo Priya se! 😊",
        parse_mode="Markdown"
    )


@bot.message_handler(func=lambda message: True)
def handle_message(message):
    user_id = message.from_user.id
    bot.send_chat_action(message.chat.id, "typing")
    try:
        response = get_ai_response(user_id, message.text)
        bot.reply_to(message, response)
    except Exception as e:
        logger.error(f"Error: {e}")
        bot.reply_to(message, "Abhi thodi busy hoon... baad mein baat karte hain 🥺")


# --- Webhook ---

@app.route(f"/{BOT_TOKEN}", methods=["POST"])
def webhook():
    json_data = request.get_json()
    update = telebot.types.Update.de_json(json_data)
    bot.process_new_updates([update])
    return "OK", 200


@app.route("/")
def index():
    return "Priya bot is running! 💕", 200


if __name__ == "__main__":
    RENDER_URL = os.environ.get("RENDER_EXTERNAL_URL")
    if RENDER_URL:
        webhook_url = f"{RENDER_URL}/{BOT_TOKEN}"
        bot.remove_webhook()
        bot.set_webhook(url=webhook_url)
        logger.info(f"Webhook set: {webhook_url}")

    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
    
