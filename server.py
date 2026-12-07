import socket
from datetime import datetime
from questions import QUESTIONS, MAX_QUESTIONS

HOST = "127.0.0.1"  # Standard loopback interface address (localhost)
PORT = 65432  # Port to listen on (non-privileged ports are > 1023)


# ---- write session log to .txt ----
def write_log(entries, player_name):
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_name = "".join(c if c.isalnum() else "_" for c in player_name) or "player"
    filename = f"session_{safe_name}_{stamp}.txt"
    with open(filename, "w", encoding="utf-8") as f:
        for entry in entries:
            f.write(entry + "\n")
    print(f"Session log saved: {filename}")


# ---- send / receive with logging ----
def recv_msg(conn, log):
    data = conn.recv(1024)
    if not data:
        return None
    msg = data.decode().strip()
    entry = f"[{datetime.now().isoformat(timespec='seconds')}] Client: {msg}"
    log.append(entry)
    print(entry)
    return msg


def send_msg(conn, log, msg):
    conn.sendall(msg.encode())
    entry = f"[{datetime.now().isoformat(timespec='seconds')}] Server: {msg}"
    log.append(entry)
    print(entry)


# ---- handle NAME and reply HELLO ----
def handle_name(conn, log):
    msg = recv_msg(conn, log)
    if msg is None:
        print("Client disconnected")
        return None
    if not msg.startswith("NAME|"):
        send_msg(conn, log, "ERROR|Expected NAME|<name>")
        return None

    player_name = msg.split("|", 1)[1].strip()
    if not player_name:
        send_msg(conn, log, "ERROR|Name cannot be empty")
        return None

    send_msg(conn, log, f"HELLO|{player_name}")
    return player_name


# ---- handle START and reply READY ----
def handle_start(conn, log):
    msg = recv_msg(conn, log)
    if msg is None:
        print("Client disconnected")
        return None
    if not msg.startswith("START|"):
        send_msg(conn, log, "ERROR|Expected START|<num_questions>")
        return None

    try:
        num = int(msg.split("|", 1)[1].strip())
    except ValueError:
        num = -1

    if num < 1 or num > MAX_QUESTIONS:
        send_msg(conn, log, f"ERROR|Choose between 1 and {MAX_QUESTIONS}")
        return None

    send_msg(conn, log, f"READY|{num}")
    return num


# ---- handle one client session ----
def handle_client(conn, addr):
    print(f"Connected by {addr}")
    log = []

    player_name = handle_name(conn, log)
    if player_name is None:
        write_log(log, "player")
        return

    num = handle_start(conn, log)
    if num is None:
        write_log(log, player_name)
        return

    print(f"{player_name} ready for {num} question(s). Bank size: {len(QUESTIONS)}")
    write_log(log, player_name)


# ---- main ----
def main():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((HOST, PORT))
        s.listen()
        print("The server is ready to receive")
        conn, addr = s.accept()
        with conn:
            handle_client(conn, addr)


if __name__ == "__main__":
    main()
