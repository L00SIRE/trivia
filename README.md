# Networked Trivia Game — Game Flow

TCP client–server trivia (Python sockets). Solo player. Multiple choice A/B/C/D.

## Game-flow architecture

```
  Player (Client)                         Server
  ─────────────────────────────────────────────────────────────
         |  TCP connect                          |
         |-------------------------------------->|
         |                                       |
         |  [prompt: enter your name]            |
         |  NAME|<name>                          |
         |-------------------------------------->|
         |  HELLO|<name>                         |
         |<--------------------------------------|
         |                                       |
         |  [prompt: how many questions?]        |
         |  START|<num_questions>                |
         |-------------------------------------->|
         |  READY|<num_questions>                |
         |<--------------------------------------|
         |                                       |
         |          === question loop ===        |
         |  QUESTION|<id>|<text>|A|B|C|D         |
         |<--------------------------------------|
         |                                       |
         |  [prompt: A/B/C/D, SKIP, or BACK]     |
         |                                       |
         |  -- if answer --                      |
         |  ANSWER|<id>|<A|B|C|D>                |
         |-------------------------------------->|
         |  RESULT|<correct|wrong>|<score_so_far>|
         |<--------------------------------------|
         |                                       |
         |  -- if skip --                        |
         |  SKIP|<id>                            |
         |-------------------------------------->|
         |  SKIPPED|<id>                         |
         |<--------------------------------------|
         |                                       |
         |  -- if back (previous unanswered) --  |
         |  BACK                                 |
         |-------------------------------------->|
         |  QUESTION|<id>|...  (earlier skipped) |
         |<--------------------------------------|
         |                                       |
         |  (repeat until all asked/skipped      |
         |   are resolved, or player finishes)   |
         |                                       |
         |          === end of game ===          |
         |  FINAL|<correct>/<total>|<percent>%   |
         |<--------------------------------------|
         |  BYE                                  |
         |-------------------------------------->|
         |  disconnect                           |
         |                                       |
         |              Server writes            |
         |           session log (.txt)          |
```

## Player experience 

1. Connect to the server.
2. Enter **name**.
3. Server greets: **Hello {name}**.
4. Enter **how many questions** to play (1 up to questions available). //if not numbers then reask the question..
5. Receive questions one at a time (random order, no repeating of question in the same session).
6. For each question, choose from options:
   - **A / B / C / D** — submit an answer
   - **SKIP** — leave it for later and move on
   - **BACK** — return to a previously skipped question (if any)
7. After all questions are answered (or remaining skips are resolved), see **final score as a percentage out of 100**.
8. Disconnect. Server saves a `.txt` log of the session (sender, message, timestamp).

## Design notes for me to answer later

- Transport: **TCP** (reliable delivery of answers and scores).
- One player per session (solo).
- Question bank starts small (about 5); more can always be added later.
- Score = {(correct / number of questions played) × 100 }"%", shown as a percentage.
- Invalid messages get an `ERROR|<reason>` reply from the server.

## AI used to create 30 question related to TCP.
