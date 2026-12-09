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


# ---- ask for name and greet (retry until server accepts) ----
def ask_name(sock, buffer):
    while True:
        name = input("Enter your name: ").strip()
        if not name:
            print("Name cannot be empty. Try again.")
            continue

        send_msg(sock, f"NAME|{name}")
        reply = recv_msg(sock, buffer)
        if reply is None:
            print("Server closed the connection")
            return None
        if reply.startswith("ERROR"):
            print(reply)
            continue
        if reply.startswith("HELLO|"):
            print(reply.replace("HELLO|", "Hello ", 1))
            return name

        print(f"Unexpected reply: {reply}")
        return None


# ---- ask how many questions (retry until server accepts) ----
def ask_num_questions(sock, buffer):
    while True:
        raw = input(f"How many questions do you want? (1-{MAX_QUESTIONS}): ").strip()
        if not raw.isdigit():
            print(f"Please enter a whole number from 1 to {MAX_QUESTIONS}.")
            continue

        num = int(raw)
        if num < 1 or num > MAX_QUESTIONS:
            print(f"Out of range. Please enter a number from 1 to {MAX_QUESTIONS}.")
            continue

        send_msg(sock, f"START|{num}")
        reply = recv_msg(sock, buffer)
        if reply is None:
            print("Server closed the connection")
            return None
        if reply.startswith("ERROR"):
            print(reply)
            continue
        if reply.startswith("READY|"):
            print(reply)
            return num

        print(f"Unexpected reply: {reply}")
        return None


# ---- show one question on screen ----
def show_question(parts):
    # parts = QUESTION|id|text|A)|B)|C)|D)
    if len(parts) < 7:
        print("ERROR|Bad QUESTION message from server")
        return None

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

        if not choice:
            print("Empty input. Use A/B/C/D, SKIP, or BACK.")
            continue

        if choice in ("A", "B", "C", "D"):
            send_msg(sock, f"ANSWER|{current_id}|{choice}")
            reply = recv_msg(sock, buffer)
            if reply is None:
                print("Server closed the connection")
                return None
            if reply.startswith("ERROR"):
                print(reply)
                continue
            if reply.startswith("RESULT|"):
                result_parts = reply.split("|")
                if len(result_parts) >= 3:
                    print(f"{result_parts[1].upper()}! Score so far: {result_parts[2]}")
                else:
                    print(reply)
                return current_id
            print(f"Unexpected reply: {reply}")
            continue

        if choice == "SKIP":
            send_msg(sock, f"SKIP|{current_id}")
            reply = recv_msg(sock, buffer)
            if reply is None:
                print("Server closed the connection")
                return None
            if reply.startswith("ERROR"):
                print(reply)
                continue
            if reply.startswith("SKIPPED|"):
                print(f"Skipped question {current_id}")
                return current_id
            print(f"Unexpected reply: {reply}")
            continue

        if choice == "BACK":
            send_msg(sock, "BACK")
            reply = recv_msg(sock, buffer)
            if reply is None:
                print("Server closed the connection")
                return None
            if reply.startswith("ERROR"):
                print(reply)
                continue
            if reply.startswith("QUESTION|"):
                parts = reply.split("|")
                new_id = show_question(parts)
                if new_id is None:
                    continue
                current_id = new_id
                continue
            print(f"Unexpected reply: {reply}")
            continue

        print("Invalid input. Use A/B/C/D, SKIP, or BACK.")


# ---- clean BYE disconnect ----
def say_bye(sock, buffer):
    try:
        send_msg(sock, "BYE")
        reply = recv_msg(sock, buffer)
        if reply == "BYE":
            print("Disconnected cleanly. Bye!")
        elif reply:
            print(reply)
        else:
            print("Disconnected.")
    except OSError:
        print("Disconnected.")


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
            if current_id is None:
                continue
            if handle_player_choice(sock, buffer, current_id) is None:
                return

        # REVIEW|<id>|<text>|<yours>|<correct>|<ok|wrong>
        elif msg.startswith("REVIEW|"):
            parts = msg.split("|")
            if len(parts) < 6:
                print(f"Bad REVIEW message: {msg}")
                continue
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
            if len(parts) >= 3:
                print(f"Game over! Score: {parts[1]} ({parts[2]})")
            else:
                print(msg)
            say_bye(sock, buffer)
            return

        elif msg.startswith("ERROR|"):
            print(msg)
            # mid-protocol fatal errors end the client loop
            return

        else:
            print(f"Unexpected message: {msg}")


# ---- main ----
def main():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.connect((HOST, PORT))
            print("Connected to the trivia server")
            buffer = [""]  # leftover TCP bytes between messages

            if ask_name(s, buffer) is None:
                return
            if ask_num_questions(s, buffer) is None:
                return
            ask_questions(s, buffer)
    except ConnectionRefusedError:
        print("Could not connect. Is the server running?")
    except KeyboardInterrupt:
        print("\nInterrupted. Closing.")


if __name__ == "__main__":
    main()
