import logging, random
from aiogram import Bot, Dispatcher, types
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils import executor
from aiogram.dispatcher.filters.state import State, StatesGroup
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiogram.dispatcher import FSMContext

API_TOKEN = "7585415003:AAFVeI9wUMioNnEyA43Xi3-FMCKJtcSD4zE"
ADMIN_ID = 7653257614
CHANNEL_ID = "@jahzshoeto"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=API_TOKEN)
dp = Dispatcher(bot, storage=MemoryStorage())

class Form(StatesGroup):
    waiting_for_post = State()
    waiting_for_delete_number = State()
    waiting_contact = State()

posts = {}

def menu():
    kb = InlineKeyboardMarkup()
    kb.add(InlineKeyboardButton("📤 Новый пост", callback_data="new_post"))
    kb.add(InlineKeyboardButton("❌ Удалить пост", callback_data="delete"))
    kb.add(InlineKeyboardButton("💬 Связаться с админом", callback_data="contact"))
    return kb

@dp.message_handler(commands=["start"])
async def start(m: types.Message):
    await m.answer("Привет! Выбери:", reply_markup=menu())

@dp.callback_query_handler(lambda c: c.data == "new_post")
async def ask_post(c: types.CallbackQuery):
    await c.message.answer("Отправь текст, фото или видео поста:")
    await Form.waiting_for_post.set()
    await c.answer()

@dp.message_handler(state=Form.waiting_for_post, content_types=types.ContentTypes.ANY)
async def got_post(m: types.Message, state: FSMContext):
    number = random.randint(100000,999999)
    posts[number] = {"from_user": m.from_user, "message": m, "approved_msg_id": None}
    await m.forward(ADMIN_ID)
    await bot.send_message(ADMIN_ID, f"Номер поста: {number}\nПользователь: @{m.from_user.username} (id {m.from_user.id})")
    await m.answer(f"Пост принят, номер: {number}")
    await state.finish()

@dp.callback_query_handler(lambda c: c.data == "delete")
async def ask_delete(c: types.CallbackQuery):
    await c.message.answer("Напиши /delete <номер>")
    await Form.waiting_for_delete_number.set()
    await c.answer()

@dp.message_handler(state=Form.waiting_for_delete_number)
async def process_delete(m: types.Message, state: FSMContext):
    args = m.text.split()
    if len(args)!=2 or not args[1].isdigit():
        await m.answer("Неправильно, пиши: /delete <номер>")
        await state.finish(); return
    num = int(args[1])
    if num not in posts or posts[num]["approved_msg_id"] is None:
        await m.answer("Такого опубликованного поста нет.")
        await state.finish(); return
    # отправим запрос тебе с реакциями
    await bot.send_message(ADMIN_ID, f"Запрос на удаление поста №{num} от @{m.from_user.username}")
    # ответ сразу, реакций пока не знаем
    await m.answer("Запрос принят. Админ проверит количество звёзд.")
    await state.finish()

@dp.message_reaction_count()
async def reaction_count(update: types.MessageReactionCountUpdated):
    # если это канал и сообщение из твой публикации
    chat = update.chat.id or update.chat.username
    if chat == CHANNEL_ID and update.message_id:
        total = 0
        for r in update.reactions:
            if getattr(r.reaction, "emoji", None) == "⭐":
                total = r.count
        # найдем пост
        for num,data in posts.items():
            if data.get("approved_msg_id") == update.message_id:
                posts[num]["stars"] = total
                if total>=10:
                    await bot.send_message(ADMIN_ID, f"Пост №{num} набрал ⭐{total}")
                break

@dp.message_handler(commands=["approve"])
async def approve(m: types.Message):
    if m.from_user.id!=ADMIN_ID:
        await m.reply("Только админ.")
        return
    arg = m.get_args()
    if not arg.isdigit(): await m.reply("Пиши /approve <номер>"); return
    num=int(arg)
    if num not in posts or posts[num]["approved_msg_id"]:
        await m.reply("Неправильный номер или уже одобрен.")
        return
    orig = posts[num]["message"]
    caption = f"Пост №{num}"
    if orig.photo: msg = await bot.send_photo(CHANNEL_ID, orig.photo[-1].file_id, caption=caption)
    elif orig.video: msg = await bot.send_video(CHANNEL_ID, orig.video.file_id, caption=caption)
    elif orig.text: msg = await bot.send_message(CHANNEL_ID, f"{caption}\n\n{orig.text}")
    else:
        await m.reply("Тип не поддержан."); return
    posts[num]["approved_msg_id"] = msg.message_id
    posts[num]["stars"] = 0
    await m.reply(f"Пост №{num} опубликован.")

@dp.message_handler(commands=["contact"])
async def contact_cmd(m: types.Message):
    await m.answer("Напиши сообщение админу:")
    await Form.waiting_contact.set()

@dp.message_handler(state=Form.waiting_contact)
async def got_contact(m: types.Message, state: FSMContext):
    await bot.send_message(ADMIN_ID, f"Сообщение от @{m.from_user.username} (id {m.from_user.id}):\n{m.text}")
    await m.answer("Сообщение отправлено администратору.")
    await state.finish()

@dp.message_handler(commands=["reply"])
async def reply_cmd(m: types.Message):
    if m.from_user.id!=ADMIN_ID:
        await m.reply("Только админ.")
        return
    parts = m.text.split(maxsplit=2)
    if len(parts)<3:
        await m.reply("Используй: /reply <user_id> <текст>"); return
    uid, text = int(parts[1]), parts[2]
    await bot.send_message(uid, f"Сообщение от админа:\n{text}")
    await m.reply("Ответ отправлен.")

if __name__=="__main__":
    executor.start_polling(dp, allowed_updates=["message","callback_query","message_reaction_count","message_reaction"], skip_updates=True)