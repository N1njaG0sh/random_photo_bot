from telebot import TeleBot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
from logic import DatabaseManager, hide_img, create_collage
import schedule
import threading
import time
import os
import cv2
from config import API_TOKEN, DATABASE

# Инициализация бота
bot = TeleBot(API_TOKEN)

# Создаем менеджер базы данных
manager = DatabaseManager(DATABASE)
manager.create_tables()

def gen_markup(id):
    markup = InlineKeyboardMarkup()
    markup.row_width = 1
    markup.add(InlineKeyboardButton("Получить!", callback_data=str(id)))
    return markup

@bot.message_handler(commands=['rating'])
def handle_rating(message):
    res = manager.get_rating() 
    res = [f'| @{x[0]:<11} | {x[1]:<11}|\n{"_"*26}' for x in res]
    res = '\n'.join(res)
    res = f'|USER_NAME    |COUNT_PRIZE|\n{"_"*26}\n' + res
    bot.send_message(message.chat.id, res)

@bot.callback_query_handler(func=lambda call: True)
def callback_query(call):
    prize_id = call.data
    user_id = call.message.chat.id

    # Проверяем лимит: должно быть меньше 3 победителей
    if manager.get_winners_count(prize_id) < 3:
        res = manager.add_winner(user_id, prize_id)
        if res:
            img = manager.get_prize_img(prize_id)
            with open(f'img/{img}', 'rb') as photo:
                bot.send_photo(user_id, photo, caption="Поздравляем! Ты получил картинку!")
        else:
            bot.send_message(user_id, 'Ты уже получил картинку!')
    else:
        bot.send_message(user_id, "К сожалению, ты не успел получить картинку! Попробуй в следующий раз!)")

@bot.message_handler(commands=['my_score'])
def get_my_score(message):
    user_id = message.chat.id
    
    # 1. Получаем список выигранных картинок пользователя
    prizes = manager.get_winners_img(user_id)
    
    # 2. Получаем все картинки из папки
    image_all = os.listdir('img')
    image_paths = []
    
    # 3. Простым циклом собираем пути (если выиграл — оригинал, если нет — размытая)
    for x in image_all:
        if x in prizes:
            image_paths.append(f'img/{x}')
        else:
            image_paths.append(f'hidden_img/{x}')
            
    # 4. Создаем коллаж с помощью нашей функции
    collage = create_collage(image_paths)
    
    # 5. Сохраняем коллаж в файл и отправляем пользователю
    photo_name = 'my_prizes.png'
    cv2.imwrite(photo_name, collage)
    
    with open(photo_name, 'rb') as photo:
        bot.send_photo(user_id, photo, caption="Твой коллаж призов!")

def send_prize_distribution():
    prize_data = manager.get_random_prize()
    
    if prize_data is None:
        print("Все призы в базе данных закончились!")
        return

    prize_id, img = prize_data[:2]
    
    manager.mark_prize_used(prize_id)
    hide_img(img)
    
    users = manager.get_users()
    for user in users:
        try:
            with open(f'hidden_img/{img}', 'rb') as photo:
                bot.send_photo(user, photo, reply_markup=gen_markup(id=prize_id))
        except Exception as e:
            print(f"Не удалось отправить сообщение пользователю {user}: {e}")
        
def schedule_thread():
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
        username = message.from_user.username if message.from_user.username else message.from_user.first_name
        manager.add_user(user_id, username)
        bot.reply_to(message, """Привет! Добро пожаловать! 
Тебя успешно зарегистрировали!
Каждый час тебе будут приходить новые картинки и у тебя будет шанс их получить!
Для этого нужно быстрее всех нажать на кнопку 'Получить!'

Только три первых пользователя получат картинку!)""")
        
def polling_thread_func():
    bot.polling(none_stop=True)

if __name__ == '__main__':
    thread_polling = threading.Thread(target=polling_thread_func)
    thread_schedule = threading.Thread(target=schedule_thread)

    thread_polling.start()
    thread_schedule.start()