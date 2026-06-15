from telebot import TeleBot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
from logic import DatabaseManager, hide_img
import schedule
import threading
import time
from config import API_TOKEN, DATABASE

# Инициализация бота
bot = TeleBot(API_TOKEN)

# Создаем менеджер базы данных для использования в функциях
manager = DatabaseManager(DATABASE)
manager.create_tables()

def gen_markup(id):
    markup = InlineKeyboardMarkup()
    markup.row_width = 1
    markup.add(InlineKeyboardButton("Получить!", callback_data=str(id)))
    return markup

@bot.callback_query_handler(func=lambda call: True)
def callback_query(call):
    prize_id = call.data
    user_id = call.message.chat.id

    # Пытаемся добавить победителя. Метод add_winner возвращает 1, если пользователь первый
    if manager.add_winner(user_id, prize_id):
        img = manager.get_prize_img(prize_id)
        with open(f'img/{img}', 'rb') as photo:
            bot.send_photo(user_id, photo, caption="Поздравляем! Вы успели забрать этот приз!")
    else:
        bot.answer_callback_query(call.id, text="Этот приз уже кто-то забрал или вы его уже получали!", show_alert=True)


def send_prize_distribution():
    # Получаем случайный приз
    prize_data = manager.get_random_prize()
    
    # Проверка: если призов больше нет в БД
    if prize_data is None:
        print("Все призы в базе данных закончились!")
        return

    prize_id, img = prize_data[:2]
    
    # Отмечаем приз как использованный и размываем картинку
    manager.mark_prize_used(prize_id)
    hide_img(img)
    
    # Рассылка всем зарегистрированным пользователям
    users = manager.get_users()
    for user in users:
        try:
            with open(f'hidden_img/{img}', 'rb') as photo:
                bot.send_photo(user, photo, reply_markup=gen_markup(id=prize_id))
        except Exception as e:
            print(f"Не удалось отправить сообщение пользователю {user}: {e}")
        

def schedule_thread():
    # Периодичность отправки скрытых картинок (сейчас стоит раз в минуту для теста)
    schedule.every().minute.do(send_prize_distribution) 
    while True:
        schedule.run_pending()
        time.sleep(1)

@bot.message_handler(commands=['start'])
def handle_start(message):
    user_id = message.chat.id
    if user_id in manager.get_users():
        bot.reply_to(message, "Ты уже зарегистрирован!")
    else:
        manager.add_user(user_id, message.from_user.username)
        bot.reply_to(message, """Привет! Добро пожаловать! 
Тебя успешно зарегистрировали!
Каждый час тебе будут приходить новые картинки и у тебя будет шанс их получить!
Для этого нужно быстрее всех нажать на кнопку 'Получить!'

Только три первых пользователя получат картинку!)""")
        

def polling_thread_func():
    bot.polling(none_stop=True)


if __name__ == '__main__':
    # Создаем и запускаем потоки для одновременной работы рассылки и самого бота
    thread_polling = threading.Thread(target=polling_thread_func)
    thread_schedule = threading.Thread(target=schedule_thread)

    thread_polling.start()
    thread_schedule.start()