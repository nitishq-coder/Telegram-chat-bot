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

# Store chat history per user
chat_histories = {}

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def get_ai_response(user_id: int, user_message: str) -> str:
    """Get response from Qwen model via HuggingFace router."""
    if user_id not in chat_histories:
        chat_histories[user_id] = [
            {
                "role": "system",
                "content": "You are a helpful and friendly AI assistant. Keep responses concise and clear.",
            }
        ]

    chat_histories[user_id].append({"role": "user", "content": user_message})

    # Keep history to last 20 messages to avoid token overflow
    if len(chat_histories[user_id]) > 21:
        system_msg = chat_histories[user_id][0]
        chat_histories[user_id] = [system_msg] + chat_histories[user_id][-20:]

    response = client.chat.completions.create(
        model="Qwen/Qwen3-Coder-30B-A3B-Instruct:featherless-ai",
        messages=chat_histories[user_id],
        max_tokens=1024,
    )

    assistant_message = response.choices[0].message.content

    chat_histories[user_id].append(
        {"role": "assistant", "content": assistant_message}
    )

    return assistant_message


# --- Telegram Handlers ---

@bot.message_handler(commands=["start"])
def handle_start(message):
    user_name = message.from_user.first_name or "there"
    bot.reply_to(
        message,
        f"👋 Hello {user_name}! I'm an AI assistant powered by Qwen.\n\n"
        "Just send me any message and I'll respond!\n"
        "Use /reset to clear our conversation history.",
    )


@bot.message_handler(commands=["reset"])
def handle_reset(message):
    user_id = message.from_user.id
    if user_id in chat_histories:
        del chat_histories[user_id]
    bot.reply_to(message, "🔄 Conversation history cleared! Let's start fresh.")


@bot.message_handler(func=lambda message: True)
def handle_message(message):
    user_id = message.from_user.id
    user_text = message.text

    # Show typing indicator
    bot.send_chat_action(message.chat.id, "typing")

    try:
        response = get_ai_response(user_id, user_text)
        bot.reply_to(message, response)
    except Exception as e:
        logger.error(f"Error getting AI response: {e}")
        bot.reply_to(
            message,
            "⚠️ Sorry, I encountered an error. Please try again later.",
        )


# --- Webhook Setup for Render ---

@app.route(f"/{BOT_TOKEN}", methods=["POST"])
def webhook():
    json_data = request.get_json()
    update = telebot.types.Update.de_json(json_data)
    bot.process_new_updates([update])
    return "OK", 200


@app.route("/")
def index():
    return "Bot is running!", 200


if __name__ == "__main__":
    # Set webhook on startup
    RENDER_URL = os.environ.get("RENDER_EXTERNAL_URL")
    if RENDER_URL:
        webhook_url = f"{RENDER_URL}/{BOT_TOKEN}"
        bot.remove_webhook()
        bot.set_webhook(url=webhook_url)
        logger.info(f"Webhook set to: {webhook_url}")

    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
  
