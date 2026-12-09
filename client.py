import socket
from questions import MAX_QUESTIONS

HOST = "127.0.0.1"  # The server's hostname or IP address
PORT = 65432  # The port used by the server


# ---- send / receive helpers (newline = end of one message) ----
def recv_msg(sock, buffer):
    while "\n" not in buffer[0]:
        data = sock.recv(1024)
        if not data:
            return None
        buffer[0] += data.decode()

    line, rest = buffer[0].split("\n", 1)
    buffer[0] = rest
    msg = line.strip()
    if not msg:
        return recv_msg(sock, buffer)
    return msg


def send_msg(sock, msg):
    sock.sendall((msg + "\n").encode())


# ---- ask for name and greet ----
def ask_name(sock, buffer):
    name = input("Enter your name: ").strip()
    while not name:
        name = input("Name cannot be empty. Enter your name: ").strip()

    send_msg(sock, f"NAME|{name}")
    reply = recv_msg(sock, buffer)
    if not reply or reply.startswith("ERROR"):
        print(reply if reply else "No reply from server")
        return None

    # HELLO|Suman -> Hello Suman
    print(reply.replace("HELLO|", "Hello ", 1))
    return name


# ---- ask how many questions ----
def ask_num_questions(sock, buffer):
    while True:
        raw = input(f"How many questions do you want? (1-{MAX_QUESTIONS}): ").strip()
        if raw.isdigit() and 1 <= int(raw) <= MAX_QUESTIONS:
            num = int(raw)
            break
        print(f"Please enter a number 1-{MAX_QUESTIONS}.")

    send_msg(sock, f"START|{num}")
    reply = recv_msg(sock, buffer)
    print(reply)
    if not reply or reply.startswith("ERROR"):
        return None
    return num


# ---- show one question on screen ----
def show_question(parts):
    # parts = QUESTION|id|text|A)|B)|C)|D)
    print("\n" + "-" * 40)
    print(f"Question {parts[1]}: {parts[2]}")
    for option in parts[3:]:
        print(f"  {option}")
    print("Type A/B/C/D, SKIP, or BACK")
    return parts[1]


# ---- handle A/B/C/D, SKIP, or BACK for current question ----
def handle_player_choice(sock, buffer, current_id):
    while True:
        choice = input("Your choice: ").strip().upper()

        if choice in ("A", "B", "C", "D"):
            send_msg(sock, f"ANSWER|{current_id}|{choice}")
            reply = recv_msg(sock, buffer)
            if not reply or reply.startswith("ERROR"):
                print(reply if reply else "No reply from server")
                if reply and reply.startswith("ERROR"):
                    continue
                return None
            if reply.startswith("RESULT|"):
                result_parts = reply.split("|")
                print(f"{result_parts[1].upper()}! Score so far: {result_parts[2]}")
            return current_id

        if choice == "SKIP":
            send_msg(sock, f"SKIP|{current_id}")
            reply = recv_msg(sock, buffer)
            if not reply or reply.startswith("ERROR"):
                print(reply if reply else "No reply from server")
                if reply and reply.startswith("ERROR"):
                    continue
                return None
            print(f"Skipped question {current_id}")
            return current_id

        if choice == "BACK":
            send_msg(sock, "BACK")
            reply = recv_msg(sock, buffer)
            if reply is None:
                return None
            if reply.startswith("ERROR"):
                print(reply)
                continue
            if reply.startswith("QUESTION|"):
                parts = reply.split("|")
                current_id = show_question(parts)
                continue
            print(reply)
            return current_id

        print("Invalid input. Use A/B/C/D, SKIP, or BACK.")


# ---- ask / answer questions (with skip/back + score + review) ----
def ask_questions(sock, buffer):
    review_started = False

    while True:
        msg = recv_msg(sock, buffer)
        if msg is None:
            print("Server closed the connection")
            return

        if msg.startswith("QUESTION|"):
            parts = msg.split("|")
            current_id = show_question(parts)
            if handle_player_choice(sock, buffer, current_id) is None:
                return

        # REVIEW|<id>|<text>|<yours>|<correct>|<ok|wrong>
        elif msg.startswith("REVIEW|"):
            parts = msg.split("|")
            if not review_started:
                print("\n" + "=" * 40)
                print("Answer review:")
                review_started = True

            qid, text, yours, right, status = parts[1], parts[2], parts[3], parts[4], parts[5]
            if status == "wrong":
                print(f"  Q{qid} WRONG — {text}")
                print(f"       Your answer: {yours} | Correct answer: {right}")
            else:
                print(f"  Q{qid} OK    — {text}")
                print(f"       Your answer: {yours}")

        elif msg.startswith("FINAL|"):
            parts = msg.split("|")
            print("=" * 40)
            print(f"Game over! Score: {parts[1]} ({parts[2]})")
            send_msg(sock, "BYE")
            bye = recv_msg(sock, buffer)
            if bye:
                print(bye)
            return

        elif msg.startswith("ERROR|"):
            print(msg)
            return

        else:
            print(msg)


# ---- main ----
def main():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.connect((HOST, PORT))
        print("Connected to the trivia server")
        buffer = [""]  # leftover TCP bytes between messages

        if ask_name(s, buffer) is None:
            return
        if ask_num_questions(s, buffer) is None:
            return
        ask_questions(s, buffer)


if __name__ == "__main__":
    main()
