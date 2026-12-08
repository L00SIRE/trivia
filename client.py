import socket
from questions import MAX_QUESTIONS

HOST = "127.0.0.1"  # The server's hostname or IP address
PORT = 65432  # The port used by the server


# ---- send / receive helpers ----
def recv_msg(sock):
    data = sock.recv(1024)
    if not data:
        return None
    return data.decode().strip()


def send_msg(sock, msg):
    sock.sendall(msg.encode())


# ---- ask for name and greet ----
def ask_name(sock):
    name = input("Enter your name: ").strip()
    while not name:
        name = input("Name cannot be empty. Enter your name: ").strip()

    send_msg(sock, f"NAME|{name}")
    reply = recv_msg(sock)
    if not reply or reply.startswith("ERROR"):
        print(reply if reply else "No reply from server")
        return None

    # HELLO|Suman -> Hello Suman
    print(reply.replace("HELLO|", "Hello ", 1))
    return name


# ---- ask how many questions ----
def ask_num_questions(sock):
    while True:
        raw = input(f"How many questions do you want? (1-{MAX_QUESTIONS}): ").strip()
        if raw.isdigit() and 1 <= int(raw) <= MAX_QUESTIONS:
            num = int(raw)
            break
        print(f"Please enter a number 1-{MAX_QUESTIONS}.")

    send_msg(sock, f"START|{num}")
    reply = recv_msg(sock)
    print(reply)
    if not reply or reply.startswith("ERROR"):
        return None
    return num


# ---- ask / answer questions (no score yet) ----
def ask_questions(sock):
    while True:
        msg = recv_msg(sock)
        if msg is None:
            print("Server closed the connection")
            return

        if msg.startswith("QUESTION|"):
            parts = msg.split("|")
            print("\n" + "-" * 40)
            print(f"Question {parts[1]}: {parts[2]}")
            for option in parts[3:]:
                print(f"  {option}")

            while True:
                choice = input("Your answer (A/B/C/D): ").strip().upper()
                if choice in ("A", "B", "C", "D"):
                    break
                print("Please enter A, B, C, or D.")

            send_msg(sock, f"ANSWER|{parts[1]}|{choice}")
            reply = recv_msg(sock)
            if not reply or reply.startswith("ERROR"):
                print(reply if reply else "No reply from server")
                return
            # NEXT means move on; ignore content for now

        elif msg == "DONE":
            print("\nAll questions finished.")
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

        if ask_name(s) is None:
            return
        if ask_num_questions(s) is None:
            return
        ask_questions(s)


if __name__ == "__main__":
    main()
