import socket
import random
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


# ---- send / receive with logging (newline = end of one message) ----
def recv_msg(conn, log, buffer):
    while "\n" not in buffer[0]:
        data = conn.recv(1024)
        if not data:
            return None
        buffer[0] += data.decode()

    line, rest = buffer[0].split("\n", 1)
    buffer[0] = rest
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


# ---- handle NAME and reply HELLO (retry on bad input) ----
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


# ---- handle START and reply READY (retry on bad / out-of-range) ----
def handle_start(conn, log, buffer):
    while True:
        msg = recv_msg(conn, log, buffer)
        if msg is None:
            print("Client disconnected")
            return None

        if not msg.startswith("START|"):
            send_msg(conn, log, "ERROR|Expected START|<num_questions>")
            continue

        raw_num = msg.split("|", 1)[1].strip()
        try:
            num = int(raw_num)
        except ValueError:
            send_msg(conn, log, f"ERROR|Not a number. Choose between 1 and {MAX_QUESTIONS}")
            continue

        if num < 1 or num > MAX_QUESTIONS:
            send_msg(conn, log, f"ERROR|Choose between 1 and {MAX_QUESTIONS}")
            continue

        send_msg(conn, log, f"READY|{num}")
        return num


# ---- format a question message ----
def format_question(q):
    return (
        f"QUESTION|{q['id']}|{q['text']}|"
        f"A) {q['A']}|B) {q['B']}|C) {q['C']}|D) {q['D']}"
    )


# ---- ask questions randomly with skip/back + score ----
def ask_questions_randomly(conn, log, buffer, num):
    selected = random.sample(QUESTIONS, num)  # random + no repeats
    by_id = {q["id"]: q for q in selected}
    queue = [q["id"] for q in selected]
    skipped = []
    answered = set()
    final_pass = False  # after skipped return, answers are required
    correct = 0
    asked = 0
    history = []  # remember every answer for the end review

    while queue or skipped:
        if not queue and skipped:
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
                return correct, asked, history

            # ---- ANSWER|<id>|<A/B/C/D> ----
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

                asked += 1
                answered.add(qid)
                is_right = choice == q["answer"]
                history.append(
                    {
                        "id": qid,
                        "text": q["text"],
                        "yours": choice,
                        "correct": q["answer"],
                        "status": "ok" if is_right else "wrong",
                    }
                )
                if is_right:
                    correct += 1
                    send_msg(conn, log, f"RESULT|correct|{correct}")
                else:
                    send_msg(conn, log, f"RESULT|wrong|{correct}")
                break

            # ---- SKIP|<id> ----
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
                if qid not in answered and qid not in skipped:
                    skipped.append(qid)
                send_msg(conn, log, f"SKIPPED|{qid}")
                break

            # ---- BACK (open oldest skipped question) ----
            elif msg == "BACK":
                if not skipped:
                    send_msg(conn, log, "ERROR|No skipped questions")
                    continue
                queue.insert(0, qid)  # put current aside
                qid = skipped.pop(0)
                q = by_id[qid]
                send_msg(conn, log, format_question(q))
                continue

            # ---- unexpected mid-game input ----
            else:
                send_msg(
                    conn,
                    log,
                    "ERROR|Unknown command. Use ANSWER|<id>|<A/B/C/D>, SKIP|<id>, or BACK",
                )
                continue

    return correct, asked, history


# ---- send answer review + final score + BYE ----
def send_final_score(conn, log, buffer, correct, asked, history):
    # REVIEW|<id>|<text>|<your_choice>|<correct_answer>|<ok|wrong>
    for item in history:
        send_msg(
            conn,
            log,
            f"REVIEW|{item['id']}|{item['text']}|{item['yours']}|{item['correct']}|{item['status']}",
        )

    percent = int((correct / asked) * 100) if asked else 0
    send_msg(conn, log, f"FINAL|{correct}/{asked}|{percent}%")

    # Wait for clean BYE from client
    msg = recv_msg(conn, log, buffer)
    if msg is None:
        print("Client closed connection without BYE")
        return
    if msg == "BYE":
        send_msg(conn, log, "BYE")
        print("Clean disconnect (BYE exchanged)")
    else:
        send_msg(conn, log, "ERROR|Expected BYE")
        # still accept a late BYE once
        msg = recv_msg(conn, log, buffer)
        if msg == "BYE":
            send_msg(conn, log, "BYE")
            print("Clean disconnect (BYE exchanged)")


# ---- handle one client session ----
def handle_client(conn, addr):
    print(f"Connected by {addr}")
    log = []
    buffer = [""]  # leftover TCP bytes between messages
    player_name = "player"

    try:
        name = handle_name(conn, log, buffer)
        if name is None:
            return
        player_name = name

        num = handle_start(conn, log, buffer)
        if num is None:
            return

        correct, asked, history = ask_questions_randomly(conn, log, buffer, num)
        if asked > 0:
            send_final_score(conn, log, buffer, correct, asked, history)
        else:
            print("No answers recorded; skipping final score")
    finally:
        write_log(log, player_name)


# ---- main ----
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
