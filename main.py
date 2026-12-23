"""Утка для Telegram. Python 3.9+ и стандартная библиотека.
Запуск на сервере с BOT_TOKEN в окружении. Используется long polling.
В личке можно сразу задавать вопросы, например «Ты утка?».
В группе отправьте /krya@ИмяБота и вопрос или ответьте на реплику бота.
"""

import sys
import json
import os
import random
import re
import time
import urllib.request
import urllib.error
from http.client import HTTPException

YES, NO, MAYBE, DOUBT = "Кря! 🦆", "Кря-кря!", "Кря-а-а? 🤔", "Кр-р-р… кря… кря-а-а…"
RULES = [
    (r"\b(на сковородку|в духовку|на ужин тебя|утку с яблоками|охотник\w*|поделишься хлебом)\b", "КРЯ-КРЯ-КРЯ! 😱"),
    (r"\b(ты гусь|ты курица|ты человек|ты бот|ты голубь)\b", NO),
    (r"\b(ты утка|ты утенок|ты здесь|ты тут|ты жива|ты со мной|слышишь меня)\b", YES),
    (r"\b(точно|уверена|уверен|сомневаешься|не врешь|правда что ли)\b", DOUBT),
    (r"\b(может быть|возможно|есть шанс|как думаешь)\b", MAYBE),
    (r"\b(серьезно|офигеть|ничего себе|представляешь)\b", "КРЯ-А-А?! 😳"),
    (r"\b(хлеб\w*|булочк\w*|пруд\w*|купаться|плавать|зернышк\w*)\b", "КРЯ! 🦆💨"),
    (r"\b(привет\w*|здравствуй\w*|здарова|ку|доброе утро)\b", "Кря! 👋"),
    (r"\b(пока|спокойной ночи|до завтра)\b", "Кря… 💤"),
    (r"\b(люблю|любишь|спасибо|умница|красотка)\b", "Кря-я-я! 🫶"),
    (r"\b(когда|почему|зачем|сколько|кто|куда|где)\b", "Кря-м-м-м… 🤷"),
    (r"\b(подумай|решай|выбирай)\b", "Крям-крям…"),
]

def quack(text):
    text = text.casefold().replace("ё", "е").strip(" ,.!:—-")
    if not text:
        return "Кря? 🦆"
    for pattern, answer in RULES:
        if re.search(pattern, text):
            return answer
    if "?" in text:
        return random.choice([YES, NO, MAYBE, DOUBT])
    return random.choice([YES, "Кря…", "Крям-крям…", "Кря-а-а?!", "Кря-м-м-м…"])

def respond(update, me):
    m = update.get("guest_message") or update.get("message") or {}
    if m.get("from", {}).get("is_bot") or m.get("chat", {}).get("type") not in ("group", "supergroup", "private"):
        return
    txt = (m.get("text") or m.get("caption") or "").strip()
    private = m["chat"]["type"] == "private" and not m.get("guest_query_id")
    if private and re.fullmatch(
            r"/start(?:@" + re.escape(me["username"]) + r")?(?:\s+.*)?", txt, re.I):
        return "sendMessage", {"chat_id": m["chat"]["id"], "text": "Кря! 👋"}
    guest = m.get("guest_query_id")
    parent = m.get("reply_to_message", {})
    direct = parent.get("from", {}).get("id") == me["id"]
    name = re.escape(me["username"])
    command = re.match(r"^/krya(?:@" + name + r")?(?=\s|$)", txt, re.I)
    mention = re.compile(r"(?<![\w/])@" + name + r"(?!\w)", re.I)
    call = re.match(r"^(?:эй[, ]+)?(?:утка|уточка|утя|кряква|🦆)(?=[\s,.:!?—-]|$)", txt, re.I)
    if txt.startswith("/") and not command:
        return
    if not ((private and txt) or guest or direct or command or mention.search(txt) or call):
        return
    if command or call:
        txt = txt[(command or call).end():]
    txt = mention.sub("", txt).strip()
    if not txt and not direct:
        txt = parent.get("text", "")
    # В личке отвечаем на несколько вопросов по порядку одним сообщением.
    questions = re.findall(r"[^?]+\?+", txt) if private and txt.endswith("?") else []
    questions = [q.strip() for q in questions if q.strip(" ?\n\t")]
    if len(questions) > 1:
        answer = "\n".join(quack(q) for q in questions[:5])
    else:
        answer = quack(txt)
    if guest:
        return "answerGuestQuery", {"guest_query_id":guest, "result":{
            "type":"article", "id":str(update["update_id"]), "title":"Кря!",
            "input_message_content":{"message_text":answer}}}
    payload = {"chat_id":m["chat"]["id"], "text":answer,
               "reply_parameters":{"message_id":m["message_id"]}}
    if m.get("is_topic_message") and m.get("message_thread_id"):
        payload["message_thread_id"] = m["message_thread_id"]
    return "sendMessage", payload

class Failure(Exception):
    pass

def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("Нет BOT_TOKEN. Заполните поле Bot Token в настройках хостинга.")
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
        raise SystemExit("Неверный формат BOT_TOKEN. Скопируйте токен целиком из BotFather.")

    def api(method, **body):
        data = json.dumps(body).encode()
        req = urllib.request.Request("https://api.telegram.org/bot"+token+"/"+method,
                                     data, {"Content-Type":"application/json"})
        try:
            with urllib.request.urlopen(req, timeout=45) as response:
                obj = json.load(response)
        except urllib.error.HTTPError as e:
            try:
                obj = json.load(e)
            except ValueError:
                raise Failure(e.code, 5) from None
        if not obj.get("ok"):
            raise Failure(obj.get("error_code"), obj.get("parameters",{}).get("retry_after",5))
        return obj["result"]

    me, offset, seen = None, 0, {}
    ready = False
    while True:
        try:
            if me is None:
                me = api("getMe")
                name = me["username"]
                print(f"Утка @{name} на связи.")
                print(f"Добавить в группу → https://t.me/{name}?startgroup=duck")
                print(f"Проверка → /krya@{name} Ты утка?")
            updates = api("getUpdates", offset=offset, timeout=25, allowed_updates=["message","guest_message"])
            if not ready:
                print("Опрос Telegram работает.")
                ready = True
            for update in updates:
                offset = update["update_id"]+1
                m = update.get("guest_message") or update.get("message") or {}
                now = time.time()
                if now - m.get("date",0) > 120:
                    continue
                result = respond(update, me)
                if not result:
                    continue
                key = (m["chat"]["id"], m["message_id"], m["date"])
                seen = {k:v for k,v in seen.items() if now-v < 125}
                if key in seen:
                    continue
                method, body = result
                api(method, **body)
                seen[key] = now
        except Failure as error:
            code, wait = error.args
            if code == 401 or (me is None and code in (400,404)):
                raise SystemExit("Telegram отклонил токен. Проверь его у BotFather.") from None
            if code == 409:
                raise SystemExit("Конфликт. Проверь, не запущена ли другая копия бота или webhook.") from None
            print("Ошибка Telegram",code,"— проверь доступ к чату. Пауза",wait,"сек.")
            time.sleep(wait)
        except (OSError, HTTPException, ValueError) as error:
            # Не пишем адрес запроса или содержимое сообщений в лог.
            reason = getattr(error, "reason", error)
            print("Нет связи с Telegram.", type(reason).__name__, "Повтор через 5 секунд.")
            ready = False
            time.sleep(5)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nУтка ушла на пруд.")
