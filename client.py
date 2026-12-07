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


# ---- main ----
def main():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.connect((HOST, PORT))
        print("Connected to the trivia server")

        if ask_name(s) is None:
            return
        if ask_num_questions(s) is None:
            return


if __name__ == "__main__":
    main()
