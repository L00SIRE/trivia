import socket
from questions import MAX_QUESTIONS

HOST = "127.0.0.1"
PORT = 65432


# messages end with a newline; buffer[0] holds leftover bytes from the last recv
def recv_msg(sock, buffer):
    while "\n" not in buffer[0]:
        data = sock.recv(1024)
        if not data:
            return None
        buffer[0] += data.decode()

    line, buffer[0] = buffer[0].split("\n", 1)
    msg = line.strip()
    if not msg:
        return recv_msg(sock, buffer)
    return msg


def send_msg(sock, msg):
    sock.sendall((msg + "\n").encode())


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


def ask_num_questions(sock, buffer):
    while True:
        raw = input(f"How many questions do you want? (1-{MAX_QUESTIONS}): ").strip()
        if not raw.isdigit() or not 1 <= int(raw) <= MAX_QUESTIONS:
            print(f"Please enter a whole number from 1 to {MAX_QUESTIONS}.")
            continue

        send_msg(sock, f"START|{raw}")
        reply = recv_msg(sock, buffer)
        if reply is None:
            print("Server closed the connection")
            return None
        if reply.startswith("ERROR"):
            print(reply)
            continue
        if reply.startswith("READY|"):
            print(reply)
            return int(raw)

        print(f"Unexpected reply: {reply}")
        return None


# parts = QUESTION|id|text|A) ...|B) ...|C) ...|D) ...
def show_question(parts):
    print("\n" + "-" * 40)
    print(f"Question {parts[1]}: {parts[2]}")
    for option in parts[3:]:
        print(f"  {option}")
    print("Type A/B/C/D, SKIP, or BACK")
    return parts[1]


# keeps asking until the current question is answered or skipped; False if the server is gone
def handle_player_choice(sock, buffer, current_id):
    while True:
        choice = input("Your choice: ").strip().upper()
        if choice in ("A", "B", "C", "D"):
            send_msg(sock, f"ANSWER|{current_id}|{choice}")
        elif choice == "SKIP":
            send_msg(sock, f"SKIP|{current_id}")
        elif choice == "BACK":
            send_msg(sock, "BACK")
        else:
            print("Invalid input. Use A/B/C/D, SKIP, or BACK.")
            continue

        reply = recv_msg(sock, buffer)
        if reply is None:
            print("Server closed the connection")
            return False

        parts = reply.split("|")
        if parts[0] == "RESULT":
            print(f"{parts[1].upper()}! Score so far: {parts[2]}")
            return True
        if parts[0] == "SKIPPED":
            print(f"Skipped question {current_id}")
            return True
        if parts[0] == "QUESTION":
            # BACK sent us a skipped question, so answer that one now
            current_id = show_question(parts)
        else:
            print(reply)


def say_bye(sock, buffer):
    try:
        send_msg(sock, "BYE")
        if recv_msg(sock, buffer) == "BYE":
            print("Disconnected cleanly. Bye!")
            return
    except OSError:
        pass
    print("Disconnected.")


def ask_questions(sock, buffer):
    review_started = False

    while True:
        msg = recv_msg(sock, buffer)
        if msg is None:
            print("Server closed the connection")
            return

        parts = msg.split("|")
        if parts[0] == "QUESTION":
            current_id = show_question(parts)
            if not handle_player_choice(sock, buffer, current_id):
                return

        # REVIEW|id|text|yours|correct|ok or wrong
        elif parts[0] == "REVIEW":
            if not review_started:
                print("\n" + "=" * 40)
                print("Answer review:")
                review_started = True

            qid, text, yours, right, status = parts[1:6]
            if status == "wrong":
                print(f"  Q{qid} WRONG - {text}")
                print(f"       Your answer: {yours} | Correct answer: {right}")
            else:
                print(f"  Q{qid} OK    - {text}")
                print(f"       Your answer: {yours}")

        elif parts[0] == "FINAL":
            print("=" * 40)
            print(f"Game over! Score: {parts[1]} ({parts[2]})")
            say_bye(sock, buffer)
            return

        elif parts[0] == "ERROR":
            print(msg)
            return

        else:
            print(f"Unexpected message: {msg}")


def main():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.connect((HOST, PORT))
            print("Connected to the trivia server")
            buffer = [""]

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
