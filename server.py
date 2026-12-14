import time
import json
import os

#путь к общей папке
SHARED_DIR = "/media/sf_shared_lab2"

REQUESTS_FILE = os.path.join(SHARED_DIR, "requests.txt")
RESPONSES_FILE = os.path.join(SHARED_DIR, "responses.txt")
REQ_LOCK = os.path.join(SHARED_DIR, "req.lock")
RESP_LOCK = os.path.join(SHARED_DIR, "resp.lock")

def acquire_lock(lock_path):
    while True:
        try:
            fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            return fd
        except FileExistsError:
            time.sleep(0.1)

def release_lock(fd, lock_path):
    try:
        os.close(fd)
    except OSError:
        pass  #дескриптор уже был закрыт ранее

    try:
        os.remove(lock_path)
    except FileNotFoundError:
        pass  #файл уже удален другим процессом
    except OSError as e:
        print(f"[ПРЕДУПРЕЖДЕНИЕ] Не удалось удалить {lock_path}: {e}")

def init_files():
    for f in [REQUESTS_FILE, RESPONSES_FILE]:
        if not os.path.exists(f):
            open(f, 'w').close()

def process_requests():
    #состояние 1 - ожидание запроса
    if not os.path.exists(REQUESTS_FILE):
        return

    fd = acquire_lock(REQ_LOCK)
    try:
        with open(REQUESTS_FILE, 'r+') as f_req:
            lines = f_req.readlines()
            f_req.seek(0)
            f_req.truncate(0)
    finally:
        release_lock(fd, REQ_LOCK)

    if not lines:
        return

    responses_to_send = []

    for line in lines:
        content = line.strip()
        if not content:
            continue
            
        print(f"\n[СЕРВЕР] Состояние 1: Получен запрос: {content}")
        
        try:
            req = json.loads(content)
            client_id = req.get('client_id', 'unknown')
            
            if req.get('message') == 'ping':
                #состояние 2.1 - Успешная обработка
                client_name = req.get('client_name', 'Неизвестный')
                print(f"[СЕРВЕР] Состояние 2.1: Обработка запроса от '{client_name}'")
                
                #состояние 3 - Формирование ответа
                response = {
                    "client_id": client_id,
                    "message": "pong",
                    "server_name": "Server"
                }
                responses_to_send.append(json.dumps(response) + "\n")
            else:
                print("[СЕРВЕР] Состояние 2.2: Ошибка логики (не 'ping')")
                responses_to_send.append(json.dumps({"client_id": client_id, "message": "error"}) + "\n")

        except json.JSONDecodeError:
            # Состояние 2.2: Ошибка формата
            print("[СЕРВЕР] Состояние 2.2: Ошибка формата JSON. Переход к ожиданию.")

    if responses_to_send:
        fd_resp = acquire_lock(RESP_LOCK)
        try:
            with open(RESPONSES_FILE, 'a') as f_resp:
                f_resp.writelines(responses_to_send)
            print("[СЕРВЕР] Состояние 3: Ответы записаны в файл.")
        finally:
            release_lock(fd_resp, RESP_LOCK)
            
    print("[СЕРВЕР] Возврат к состоянию 1: ожидание новых запросов.")

def main():
    #очистка зависших lock-файлов после некорректного завершения
    for lock_file in [REQ_LOCK, RESP_LOCK]:
        if os.path.exists(lock_file):
            try:
                os.remove(lock_file)
            except OSError:
                pass
                
    init_files()
    print("*-=-=-=- СЕРВЕР ЗАПУЩЕН -=-=-=-*")
    try:
        while True:
            process_requests()
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n*=-=-=- СЕРВЕР ОСТАНОВЛЕН -=-=-=*")

if __name__ == "__main__":
    main()