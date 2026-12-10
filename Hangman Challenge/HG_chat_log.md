# Hangman bot assignment
_Exported on 10/8/2026 at 17:42:18 EDT from Cursor (3.23.23)_

---

**User**

For assignment #12, see foldler with example code. My job is to write a program that plays Hangman through the class server. The server owns the hidden word and all game rules. Your bot is only an HTTP client: it looks at public game state and returns the next letter. You may use the public words/ lists as a training dictionary. You must not read the hidden word from the API while a game is still playing. The field "word" appears only after a win or loss.

This is the command line to evaluate the random_bot:
python3 random_bot.py --evaluate --name NETID --url https://hangman-ex89.onrender.com
Use netid egt23001.

2. What you implement
One method:
def choose_letter(self, state: dict) -> str:

    ...

Return a single lowercase letter a–z that is not already in state["guessed_letters"].
Use the shared runner so you do not write the HTTP loop yourself:

from bot_examples.runner import run_cli
class MyBot:
    def choose_letter(self, state):
        guessed = set(state.get("guessed_letters") or [])
        for letter in "etaoinshrdlucmfwypvbgkjqxz":
            if letter not in guessed:
                return letter
        return "z"

if __name__ == "__main__":
    raise SystemExit(run_cli(MyBot(), "My bot"))

Save that as my_bot.py in the project root (or under bot_examples/) and run:
python3 my_bot.py --difficulty easy --games 20
python3 my_bot.py --evaluate --name YOUR_NETID

--name is the label on the leaderboard. Use your NetID (or NetID-BotName) so your run is identifiable. Names are not unique and are not a login.

3. Public game state
While status is "playing", state looks like this:
{

  "pattern": "e _ _ _ e",
  "guessed_letters": ["e", "z"],
  "incorrect_letters": ["z"],
  "remaining_guesses": 5,
  "status": "playing"
}
(see photo)
Do not use word until the game is over. Treat a missing word as normal, not as a bug. If you parse the pattern, split on spaces: slots = state["pattern"].split()   # ["e", "_", "_", "_", "e"]

---

**Cursor**

I'll look through the Assignment 12 example code and how the runner expects a bot to choose letters, then implement `my_bot.py` for netid `egt23001`.

The example bot only guesses at random. I’ll check the word lists and the live game state, then build a bot that picks the next letter from the public pattern.

Evaluation games include difficulty and run 300 rounds, scored as 100 plus 10 times lives left on a win. I’ll test a dictionary strategy locally, then wire it into the bot.

---

**User**

These are the rest of the rules of the assignment:
4. Two ways to play
Casual practice (--difficulty and --games)
Your bot picks a difficulty. The runner calls POST /api/games, then guesses until the game ends. Use this while developing.

Official evaluation (--evaluate --name ...)
The server chooses 300 words: 100 easy, 100 medium, 100 hard. You cannot pick the word, difficulty, or order. You cannot skip or restart a bad game. Upcoming words are never returned. A remote evaluation can take several minutes. Let it finish. If you interrupt it, the run is abandoned and is not ranked.

5. API (if you write your own client)
You can use HangmanApiClient in api_client.py instead of raw HTTP.

Casual:
POST /api/games with {"difficulty":"easy"} → game_id
POST /api/games/{id}/guess with {"letter":"e"} until won or lost

Official:
POST /api/evaluation/start with {"name":"YOUR_NETID"} only
POST /api/evaluation/{id}/guess with {"letter":"e"} only
When the current game ends, POST /api/evaluation/{id}/next
Repeat until evaluation_status is "completed"
GET /api/evaluation/{id}/results
Start accepts only name. Guess accepts only letter. Extra fields such as word or difficulty return 400.

6. Rules that will abandon your run
- More than 20 invalid or duplicate guesses in one evaluation game
- Idle for 5 minutes (no request)
- Disconnect before all 300 games finish
- Guessing something that is not a single A–Z letter
- Invalid/duplicate guesses do not change the board or the score; they only count against the invalid-guess limit.

7. Scoring and the leaderboard
Each finished evaluation game is scored, then the scores are added(see second photo for example). A perfect win is 160. Only completed official evaluations appear on GET /api/leaderboard. Rank order:
More wins
Higher total score
More remaining lives on wins
Fewer average guesses
The board is in memory. It resets when the server restarts.
￼

8. Suggested progression
The repo includes three reference bots. Read them; do not just copy the last one if the assignment asks you to build your own strategy.
Random unused letters — bot_examples/random_bot.py
English letter frequency — bot_examples/frequency_bot.py (e, t, a, …)
Dictionary filter — bot_examples/dictionary_bot.py
Keep training words that still match the pattern and misses, then guess the letter that appears in the most remaining candidates. English frequency is only a tie-breaker.
Your own improvement: better candidate ranking, entropy / information gain, or a larger training list.
The public files words/easy.txt, words/medium.txt, and words/hard.txt are allowed as training data. The server may use a hidden evaluation list that is not in the repo. A good bot should still play well when the secret is not in your dictionary.

9. Common mistakes
Guessing a letter that is already in guessed_letters
Treating pattern as "e___e" instead of "e _ _ _ e"
Using state["word"] while status is "playing"
Sending extra JSON fields on evaluation start or guess
Stopping an --evaluate run halfway
Using a generic --name such as MyBot (several students will collide)

10. Checklist before you submit a leaderboard run
Server is reachable (--url if not local)
choose_letter returns one unused lowercase letter
You tested with --difficulty easy --games 20 --url https://hangman-ex89.onrender.com
You run --evaluate --name YOUR_NETID and let all 300 games finish. Your name appears on the leaderboard after a completed run.


I want to know what would make my bot the fastest. What are your suggestions?

---

**Cursor**

A perfect win is 160, so the fastest bot is the one that misses as rarely as possible. I’ll check the reference bots and the cases a simple frequency guess still loses, then suggest what actually improves that.

A perfect win is 160: 100 for the win plus 10 for each life you still have. You start with 6, so every miss costs 10 points and one guess. The fastest bot is the one that still wins and almost never misses.

The current leader is 299/300 with about 5.12 lives left (score 45,220). 300 wins ranks above that no matter how slow those wins are. After that, each avoided miss is worth 10 points.

## What to optimize

Guess the letter that maximizes expected score:

`100 × P(win) + 10 × E[lives left]`

Lives left already include losses as 0. That is the whole leaderboard: wins first, then score, then lives, then fewer guesses. On a win, guess count and lives move together, because you must guess every distinct letter in the word. The only waste is a miss.

## Why the reference dictionary bot is not the fastest

Filtering to words that match the pattern and the misses, then guessing the letter that appears in the most candidates, is the right baseline. On the public lists it wins 632 of 633 words and leaves about 5.23 lives when it uses the difficulty list.

It loses `camp`. After `e` and `o` miss, then `a` hits, frequency spends the remaining lives on `d`, `l`, `i`, and `n` and dies with `bank` and `camp` still both possible. With 2 lives, `bank` versus `camp` is a forced win: one distinguishing letter either hits or names the other word, and the last life is enough to spell it. Frequency arrives there with 1 life and flips a coin.

Raw entropy is worse on this scoring. It lost `bank`, `camp`, and `young` as well, because a clean split that often misses spends the lives you needed later.

All 84 easy 4-letter words are winnable together in 6 lives. Frequency’s early guesses are what make `camp` unwinnable, so the lookahead has to start while the list is still large.

## The strategy that wins faster

1. **Filter the training list** for this difficulty, length, pattern, and misses. Split the pattern on spaces (`"e _ _ _ e"` → `["e", "_", "_", "_", "e"]`). A blank cannot be a letter you have already revealed.

2. **While several words remain, look ahead.** Prefer a letter that keeps every remaining word winnable with the lives you have. Among those, pick the one with the highest expected score above. Precompute that policy. A full search of the 4-letter list is about 11 million positions; doing it during the match will idle the evaluation out (the server abandons a run after 5 minutes with no request). At guess time this should be a lookup.

3. **Take a guaranteed hit when it still teaches you something.** If a letter is in every candidate, it cannot cost a life. Among those, pick the one whose positions split the list the most.

4. **When one word is left, guess only its missing letters.** Nothing else can be faster. The order does not change the score.

5. **Use a bigger dictionary only after the training list is empty.** The server may test a word that is not in `words/`. Switching then, with the pattern and misses you already have, saves that game. Mixing a large list in from the first guess adds candidates and extra misses on the words that were in the small list, which is most of the 300.

6. **Trust `difficulty` on an evaluation.** Those responses include it, and the three lists do not overlap. That is worth about a tenth of a life versus pooling easy and medium. Casual games omit it; length still separates a lot of them (4 is easy-only, 10–12 are hard-only).

English order (`e, t, a, …`) is only the tie-break when two letters sit in the same number of candidates.

The ceiling is 300 × 160 = 48,000. A bot that wins every training word and misses less than once per game is what beats 45,220.

---

**User**

How would I implement and run this strategy?

---

**Cursor**

The useful version of that strategy is a dictionary filter plus a lookahead that avoids misses, precomputed enough that each guess stays fast. I’ll check which lookahead actually wins the practice lists, then put it in `my_bot.py` and show the exact commands.

Frequency guessing already wins every practice word except `camp`, and it loses that one by spending lives too early. I’ll implement that filter, plus a 4-letter policy that only changes a guess when frequency would make some remaining word unwinnable, then show the commands to run it.

The bot is in `Assignment #12/bot_examples/my_bot.py`. It already won 20/20 easy games on the class server.

`choose_letter` only looks at the public board. It splits the pattern on spaces, drops any training word that disagrees with the revealed letters or the misses, then:

- If one word is left, it guesses a missing letter from that word. Those guesses cannot cost a life.
- If several words are left, it guesses the letter that appears in the most of them. `e, t, a, …` is only the tie-break.
- On easy 4-letter words it uses a saved table instead, and only when the usual letter would make some remaining word unwinnable. That is the case that loses `camp`: `e` then `o` spend lives until `bank` and `camp` are still both possible and one life is left. The table wins every word in the three training lists, 633/633, with about 5.22 lives left.
- If the secret is not in the training lists, it repeats the same filter on the Mac word list (`/usr/share/dict/words`).

Casual games do not send `difficulty`, so the bot reads `--difficulty` from the command you launch. Evaluation games include it on each response. The first launch builds `easy4_policy.pkl` next to the bot; that file is already there, so the next launch skips the build.

From `Assignment #12/bot_examples`:

```bash
python3 my_bot.py --difficulty easy --games 20 --url https://hangman-ex89.onrender.com
```

That run was 20 wins, 0 losses, 5.60 guesses on average, 4.80 lives left on average.

The official run is the same program with a different flag. It plays all 300 words, takes several minutes, and is only ranked if it finishes. Leave it running.

```bash
python3 my_bot.py --evaluate --name egt23001 --url https://hangman-ex89.onrender.com
```

---

**User**

Can you explain how the code works so I can better understand the strategy?

---

**Cursor**

I’ll walk through `my_bot.py` in the order a guess is actually chosen, starting from the public board and ending at the one letter it returns.

The bot never sees the hidden word. Each turn it throws away every training word that could not produce the current board, then guesses the letter that is in the most words still left. A correct guess is free. A miss costs one of the six lives, and a finished win is worth 100 plus 10 points per life you still have, so the whole strategy is "win, and miss as rarely as possible."

## One guess

The runner calls `choose_letter` with the public state. The pattern is split on spaces, so `"e _ _ _ e"` becomes `["e", "_", "_", "_", "e"]`.

```246:268:Assignment #12/bot_examples/my_bot.py
    def choose_letter(self, state: dict[str, Any]) -> str:
        guessed = {str(letter).lower() for letter in (state.get("guessed_letters") or [])}
        wrong = {str(letter).lower() for letter in (state.get("incorrect_letters") or [])}
        slots = str(state.get("pattern") or "").split()
        revealed = {slot for slot in slots if slot != "_"}
        guessed |= revealed
        lives = int(state.get("remaining_guesses") or 0)
        difficulty = state.get("difficulty") or self._cli_difficulty

        candidates = _matching(self._pool(difficulty, len(slots)), slots, revealed, wrong)
        if not candidates:
            candidates = _matching(self._fallback_pool(len(slots)), slots, revealed, wrong)
            return self._usable(_frequency(candidates, guessed), guessed)

        if len(set(candidates)) == 1:
            return self._usable(_spell(candidates[0], guessed), guessed)

        if difficulty == "easy" and len(slots) == 4:
            planned = self._planned_easy4(candidates, guessed, lives)
            if planned is not None:
                return self._usable(planned, guessed)

        return self._usable(_frequency(candidates, guessed), guessed)
```

There are four outcomes, in this order.

**1. Keep only words that fit the board.** A word survives `_matching` when it has the same length, every revealed letter sits in the right slot, a blank is not a letter you have already found, and it contains none of the misses. For `e _ _ _ e` with miss `z`, `eagle` fails because the blank in the middle would have shown the second `e`. `erase` fails because it contains `z`. `elite` stays.

The word list is the file for this difficulty: `easy.txt`, `medium.txt`, or `hard.txt`. Evaluation responses include `difficulty`. A casual game does not, so the bot reads the same `--difficulty` flag the runner uses. The runner's default is medium.

**2. One word left: spell it.** `_spell` returns the next letter in that word you have not tried. Every one of those guesses hits, so the lives you have stay until the word is filled. Guess order does not change the score.

**3. Easy 4-letter words use a saved table.** This is the only place the bot looks ahead. It is explained below. If the table has no row for this board, it falls through to the normal rule.

**4. Otherwise guess the most common remaining letter.** `_frequency` counts words, not raw occurrences. In `bank` and `camp`, `a` is already revealed, so it counts `b`, `n`, `k`, `c`, `m`, and `p` once each. The letter that sits in the most candidates is the guess. If two letters tie, `etaoinshrdlucmfwypvbgkjqxz` breaks the tie. A letter that is in every candidate has the highest possible count, so a guaranteed hit is taken automatically.

`_usable` is a last check: the return value has to be one unused `a`–`z` letter. Twenty invalid or repeated guesses in one evaluation game abandon the run.

## Why 4-letter words are special

On the training lists, "most common letter" already wins 632 of 633 words. The loss is `camp`.

There are 84 easy 4-letter words. `e` is in 43 of them, so it is the first guess. For `camp` that misses. `o` is next and also misses. After `a` hits, the board is `_ a _ _` and these twelve words are left: `ball`, `bank`, `camp`, `dark`, `hair`, `hand`, `hard`, `lady`, `land`, `talk`, `wait`, `wall`. The popular letters from there are `d`, `l`, `i`, and `n`. All four miss for `camp`. That is six misses. The game ends on `n` with `bank` and `camp` still both possible.

With two lives, `bank` versus `camp` is a sure win. Guess `b`. If it hits, the word is `bank` and you spell `n` and `k` for free. If it misses, the word must be `camp`, and the one life you have left is enough to spell `c`, `m`, and `p`, because those guesses hit. The frequency rule arrives at that position with one life, so the distinguishing guess is a coin flip.

Before the first game, `_build_easy4_policy` plays that decision out for every answer the server could give. At each board it tries letters from most common to least and asks: after this guess, can every word that would remain still be won with the lives that hit or miss would leave? A miss passes `lives - 1` to that group. A hit keeps the same lives and splits the words by where the letter sits. It stops at the first letter for which the answer is yes. Most of the time that letter is the ordinary frequency guess. It changes the guess only on the boards where the popular letter would strand a word, which is what saves `camp`.

Those choices are stored in `easy4_policy.pkl`, 61 boards in all. During a game `_planned_easy4` turns the current candidate list into that same key and reads the letter back. It does not search again.

## If the word is not in the class lists

The server is allowed to use a word that is not in `words/`. When the filter returns nothing, the bot loads `/usr/share/dict/words`, keeps the lowercase ones of the same length, and applies the same pattern filter and the same "most common letter" rule. The big list is not mixed in while any class word still fits. Doing that would add candidates and extra misses on the words the class list already solves.

