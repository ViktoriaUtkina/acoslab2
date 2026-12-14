import time
import json
import os
import uuid

#путь к общей папке
SHARED_DIR = "/media/sf_shared_lab2"

REQUESTS_FILE = os.path.join(SHARED_DIR, "requests.txt")
RESPONSES_FILE = os.path.join(SHARED_DIR, "responses.txt")
REQ_LOCK = os.path.join(SHARED_DIR, "req.lock")
RESP_LOCK = os.path.join(SHARED_DIR, "resp.lock")

MAX_ATTEMPTS = 3
WAIT_TIMEOUT = 15      #15 секунд на попытку
CHECK_INTERVAL = 3     #проверка каждые 3 секунды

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

def send_request(client_id, name):
    #состояние 1 - Создание и отправка запроса
    fd = acquire_lock(REQ_LOCK)
    try:
        request_data = {"client_id": client_id, "client_name": name, "message": "ping"}
        with open(REQUESTS_FILE, 'a') as f_req:
            f_req.write(json.dumps(request_data) + "\n")
    finally:
        release_lock(fd, REQ_LOCK)
    print(f"[КЛИЕНТ] Состояние 1: Запрос 'ping' отправлен.")

def wait_for_response(client_id, name):
    #состояние 2 - Ожидание ответа
    print(f"[КЛИЕНТ] Состояние 2: Ожидание ответа (таймаут {WAIT_TIMEOUT} сек)...")
    start_time = time.time()
    
    while time.time() - start_time < WAIT_TIMEOUT:
        my_response = None
        fd = acquire_lock(RESP_LOCK)
        try:
            if os.path.exists(RESPONSES_FILE):
                with open(RESPONSES_FILE, 'r+') as f_resp:
                    lines = f_resp.readlines()
                    remaining_lines = []
                    
                    for line in lines:
                        try:
                            resp = json.loads(line.strip())
                            if resp.get("client_id") == client_id:
                                my_response = resp
                            else:
                                remaining_lines.append(line)
                        except json.JSONDecodeError:
                            remaining_lines.append(line)
                    
                    if my_response:
                        f_resp.seek(0)
                        f_resp.truncate(0)
                        f_resp.writelines(remaining_lines)
        finally:
            release_lock(fd, RESP_LOCK)
            
        if my_response:
            #состояние 3 - Чтение ответа
            print(f"[КЛИЕНТ] Состояние 3: Ответ получен: {my_response.get('message')}")
            return my_response
            
        time.sleep(CHECK_INTERVAL)
        
    return False

def main():
    
    print("*-=-=-=- КЛИЕНТ ЗАПУЩЕН -=-=-=-*")
    name = input("Введите имя клиента: ").strip() or "Client"
    client_id = str(uuid.uuid4())
    
    print(f"\nКлиент '{name}' (ID: {client_id[:8]}...) готов.")
    print("Команды: 'ping' - отправить запрос, 'quit' - выход.")

    while True:
        try:
            command = input("\n> ").strip().lower()
            if command == 'quit':
                break
            elif command == 'ping':
                attempts = 0
                while attempts < MAX_ATTEMPTS:
                    send_request(client_id, name)
                    response = wait_for_response(client_id, name)
                    
                    if response:
                        if response.get('message') == 'pong':
                            print("[КЛИЕНТ] Успех. Возврат к состоянию 1.")
                            break
                        else:
                            print("[КЛИЕНТ] Состояние 4: Получена ошибка от сервера.")
                            break
                    else:
                        attempts += 1
                        print(f"[КЛИЕНТ] Состояние 4: Таймаут (попытка {attempts}/{MAX_ATTEMPTS}).")
                        if attempts < MAX_ATTEMPTS:
                            print("[КЛИЕНТ] Переход 4 -> 1: Повторная попытка...")
                            time.sleep(1)
                            
                if attempts >= MAX_ATTEMPTS:
                    print(f"\n{'*=*'*15}")
                    print("НЕТ СОЕДИНЕНИЯ С СЕРВЕРОМ")
                    print(f"{'*=*'*15}")
            else:
                print("Неизвестная команда. Используйте 'ping' или 'quit'.")
        except KeyboardInterrupt:
            print("\nКлиент остановлен.")
            break

if __name__ == "__main__":
    main()