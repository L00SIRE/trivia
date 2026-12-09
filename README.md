# Networked Trivia Game

CISC 288 Project 2. Solo trivia game. Client and server talk with Python TCP sockets.

## How to run

Need Python 3. No pip installs. Just the standard library.

Open the project folder. Start the server first.

Terminal 1:
```
python3 server.py
```

Terminal 2:
```
python3 client.py
```

Then type your name, then how many questions you want (1 to 30).
For each question type A, B, C, or D. You can also type SKIP or BACK.
At the end it shows which ones you got wrong and the score as a percent.
Both sides send BYE and close.
The server saves a log file named like session_Name_date.txt.

Server address is 127.0.0.1 port 65432 (same computer).

## Why TCP

I used TCP because the game is turn based. If an answer or the score gets lost, the game is wrong. TCP keeps the messages in order and tries again if something drops. UDP would mean I have to build that myself, which this project does not need.

## Files

- server.py : waits for the client, checks answers, keeps score, writes the log
- client.py : connects and asks the player for input
- questions.py : 30 multiple choice questions

## Messages

Text messages, pieces split by |. Each message ends with a newline so they do not stick together.

Client to server:
- NAME|name
- START|number
- ANSWER|id|A   (or B C D)
- SKIP|id
- BACK
- BYE

Server to client:
- HELLO|name
- READY|number
- QUESTION|id|text|A) ...|B) ...|C) ...|D) ...
- RESULT|correct|score    or RESULT|wrong|score
- SKIPPED|id
- REVIEW|id|text|your answer|right answer|ok or wrong
- FINAL|correct/asked|percent%
- BYE
- ERROR|reason

## What the game does

1. Client connects.
2. Ask for name. Empty name gets rejected and asked again.
3. Server says Hello name.
4. Ask how many questions. If it is not a number, or it is outside 1-30, ask again.
5. Server picks that many questions at random. No repeat in the same game.
6. Player answers, skips, or goes back to a skipped one.
7. After all of them are answered, server sends a review of every answer and the final percent.
8. Client sends BYE, server sends BYE back, then the log is written.

Score is (correct / answered) * 100.

## If the input is bad

- empty name: ERROR and try again
- bad question count: ERROR and try again
- answer that is not A B C D, or some random command: ERROR and the same question stays up
- on the last pass, SKIP is not allowed. You have to answer what you skipped.

## Log file (extra credit)

After the session the server writes a .txt file.
Each line has the time, who sent it (Client or Server), and the message.

## Diagram

```
Client                          Server
  |---- connect --------------->|
  |---- NAME|name ------------->|
  |<--- HELLO|name -------------|
  |---- START|n --------------->|
  |<--- READY|n ----------------|
  |<--- QUESTION|... -----------|
  |---- ANSWER or SKIP or BACK >|
  |<--- RESULT or next Q -------|
  |<--- REVIEW|... -------------|
  |<--- FINAL|score|percent ----|
  |---- BYE ------------------->|
  |<--- BYE --------------------|
  |     server writes the log
```

## Notes for the presentation

- TCP because answers and the score have to arrive and stay in order.
- Client sends one message, server reads it, checks it, sends a reply.
- Server gets the client from accept(). That gives conn (the socket) and addr (ip and port).
- Messages are the list above.
- Bad request gets ERROR|reason. Name and question count can be retried. A bad answer does not end the game.
- From class / Kurose: client-server, sockets, TCP reliable delivery, application layer protocol.
- I worked alone.

## What I used

Class socket example (the upper case client/server), Python docs for socket, and the textbook for TCP vs UDP.
I used AI to help write the 30 TCP questions and to understand some socket calls. I changed the code to match this game and tested it in two terminals.
