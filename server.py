import socket
import random
from datetime import datetime
from questions import QUESTIONS, MAX_QUESTIONS

HOST = "127.0.0.1"
PORT = 65432


def write_log(entries, player_name):
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    # name comes from the client, so keep it from turning into a path
    safe_name = "".join(c if c.isalnum() else "_" for c in player_name)
    filename = f"session_{safe_name}_{stamp}.txt"
    with open(filename, "w", encoding="utf-8") as f:
        for entry in entries:
            f.write(entry + "\n")
    print(f"Session log saved: {filename}")


# messages end with a newline; buffer[0] holds leftover bytes from the last recv
def recv_msg(conn, log, buffer):
    while "\n" not in buffer[0]:
        data = conn.recv(1024)
        if not data:
            return None
        buffer[0] += data.decode()

    line, buffer[0] = buffer[0].split("\n", 1)
    msg = line.strip()
    if not msg:
        return recv_msg(conn, log, buffer)

    entry = f"[{datetime.now().isoformat(timespec='seconds')}] Client: {msg}"
    log.append(entry)
    print(entry)
    return msg


def send_msg(conn, log, msg):
    conn.sendall((msg + "\n").encode())
    entry = f"[{datetime.now().isoformat(timespec='seconds')}] Server: {msg}"
    log.append(entry)
    print(entry)


def handle_name(conn, log, buffer):
    while True:
        msg = recv_msg(conn, log, buffer)
        if msg is None:
            print("Client disconnected")
            return None

        if not msg.startswith("NAME|"):
            send_msg(conn, log, "ERROR|Expected NAME|<name>")
            continue

        player_name = msg.split("|", 1)[1].strip()
        if not player_name:
            send_msg(conn, log, "ERROR|Name cannot be empty")
            continue

        send_msg(conn, log, f"HELLO|{player_name}")
        return player_name


def handle_start(conn, log, buffer):
    while True:
        msg = recv_msg(conn, log, buffer)
        if msg is None:
            print("Client disconnected")
            return None

        if not msg.startswith("START|"):
            send_msg(conn, log, "ERROR|Expected START|<num_questions>")
            continue

        try:
            num = int(msg.split("|", 1)[1])
        except ValueError:
            send_msg(conn, log, f"ERROR|Not a number. Choose between 1 and {MAX_QUESTIONS}")
            continue

        if num < 1 or num > MAX_QUESTIONS:
            send_msg(conn, log, f"ERROR|Choose between 1 and {MAX_QUESTIONS}")
            continue

        send_msg(conn, log, f"READY|{num}")
        return num


def format_question(q):
    return f"QUESTION|{q['id']}|{q['text']}|A) {q['A']}|B) {q['B']}|C) {q['C']}|D) {q['D']}"


# returns (correct, review lines), or None if the client left mid-game
def ask_questions_randomly(conn, log, buffer, num):
    selected = random.sample(QUESTIONS, num)
    by_id = {q["id"]: q for q in selected}
    queue = [q["id"] for q in selected]
    skipped = []
    final_pass = False  # once we're back on skipped questions, they must be answered
    correct = 0
    review = []

    while queue or skipped:
        if not queue:
            queue = skipped
            skipped = []
            final_pass = True

        qid = queue.pop(0)
        q = by_id[qid]
        send_msg(conn, log, format_question(q))

        while True:
            msg = recv_msg(conn, log, buffer)
            if msg is None:
                print("Client disconnected during questions")
                return None

            if msg.startswith("ANSWER|"):
                parts = msg.split("|")
                if len(parts) != 3:
                    send_msg(conn, log, "ERROR|Use ANSWER|<id>|<A/B/C/D>")
                    continue
                try:
                    ans_id = int(parts[1])
                except ValueError:
                    send_msg(conn, log, "ERROR|Invalid question id")
                    continue
                choice = parts[2].strip().upper()
                if ans_id != qid:
                    send_msg(conn, log, "ERROR|Wrong question id")
                    continue
                if choice not in ("A", "B", "C", "D"):
                    send_msg(conn, log, "ERROR|Answer must be A, B, C, or D")
                    continue

                is_right = choice == q["answer"]
                if is_right:
                    correct += 1
                review.append(f"REVIEW|{qid}|{q['text']}|{choice}|{q['answer']}|{'ok' if is_right else 'wrong'}")
                send_msg(conn, log, f"RESULT|{'correct' if is_right else 'wrong'}|{correct}")
                break

            elif msg.startswith("SKIP|"):
                if final_pass:
                    send_msg(conn, log, "ERROR|Must answer remaining questions")
                    continue
                parts = msg.split("|")
                if len(parts) != 2:
                    send_msg(conn, log, "ERROR|Use SKIP|<id>")
                    continue
                try:
                    skip_id = int(parts[1])
                except ValueError:
                    send_msg(conn, log, "ERROR|Invalid question id")
                    continue
                if skip_id != qid:
                    send_msg(conn, log, "ERROR|Wrong question id")
                    continue
                skipped.append(qid)
                send_msg(conn, log, f"SKIPPED|{qid}")
                break

            elif msg == "BACK":
                if not skipped:
                    send_msg(conn, log, "ERROR|No skipped questions")
                    continue
                # current question goes back to the front of the line
                queue.insert(0, qid)
                qid = skipped.pop(0)
                q = by_id[qid]
                send_msg(conn, log, format_question(q))

            else:
                send_msg(conn, log, "ERROR|Unknown command. Use ANSWER|<id>|<A/B/C/D>, SKIP|<id>, or BACK")

    return correct, review


def send_final_score(conn, log, buffer, correct, review, num):
    for line in review:
        send_msg(conn, log, line)

    percent = int(correct / num * 100)
    send_msg(conn, log, f"FINAL|{correct}/{num}|{percent}%")

    msg = recv_msg(conn, log, buffer)
    if msg == "BYE":
        send_msg(conn, log, "BYE")
        print("Clean disconnect (BYE exchanged)")
    elif msg is None:
        print("Client closed connection without BYE")
    else:
        send_msg(conn, log, "ERROR|Expected BYE")


def handle_client(conn, addr):
    print(f"Connected by {addr}")
    log = []
    buffer = [""]
    player_name = "player"

    try:
        name = handle_name(conn, log, buffer)
        if name is None:
            return
        player_name = name

        num = handle_start(conn, log, buffer)
        if num is None:
            return

        result = ask_questions_randomly(conn, log, buffer, num)
        if result is None:
            return
        correct, review = result
        send_final_score(conn, log, buffer, correct, review, num)
    except ConnectionError:
        # client vanished without a clean close (TCP reset or broken pipe)
        print("Client disconnected")
    finally:
        write_log(log, player_name)


def main():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((HOST, PORT))
        s.listen()
        print("The server is ready to receive")
        conn, addr = s.accept()
        with conn:
            handle_client(conn, addr)


if __name__ == "__main__":
    main()
