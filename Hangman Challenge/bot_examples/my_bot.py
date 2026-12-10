from __future__ import annotations

import hashlib
import pickle
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bot_examples.runner import run_cli

HERE = Path(__file__).resolve().parent
WORDS_DIR = HERE / "words"
POLICY_PATH = HERE / "easy4_policy.pkl"
FREQ = "etaoinshrdlucmfwypvbgkjqxz"
FREQ_INDEX = {letter: index for index, letter in enumerate(FREQ)}
SYSTEM_WORDS = Path("/usr/share/dict/words")


def _read_list(path: Path) -> tuple[str, ...]:
    return tuple(
        line.strip().lower()
        for line in path.read_text().splitlines()
        if line.strip()
    )


def _cli_difficulty(argv: list[str]) -> str | None:
    """Difficulty the shared runner will use, when this process can know it.

    Official evaluation puts difficulty on each game state instead. Casual
    play does not, so the bot reads the same flag the runner parses.
    """
    if "--evaluate" in argv:
        return None
    for index, arg in enumerate(argv):
        if arg == "--difficulty" and index + 1 < len(argv):
            return argv[index + 1]
        if arg.startswith("--difficulty="):
            return arg.split("=", 1)[1]
    return "medium"


def _load_fallback() -> dict[int, tuple[str, ...]]:
    """Lowercase English words, used only after the training lists miss."""
    grouped: dict[int, list[str]] = {}
    if not SYSTEM_WORDS.is_file():
        return {}
    seen: set[str] = set()
    for line in SYSTEM_WORDS.read_text(errors="ignore").splitlines():
        word = line.strip()
        if not word.isalpha() or not word.islower() or word in seen:
            continue
        seen.add(word)
        grouped.setdefault(len(word), []).append(word)
    return {length: tuple(words) for length, words in grouped.items()}


def _matching(
    words: tuple[str, ...] | list[str],
    slots: list[str],
    revealed: set[str],
    wrong: set[str],
) -> list[str]:
    length = len(slots)
    found: list[str] = []
    for word in words:
        if len(word) != length:
            continue
        if any(char in wrong for char in word):
            continue
        if all(
            (char == slot) if slot != "_" else char not in revealed
            for char, slot in zip(word, slots)
        ):
            found.append(word)
    return found


def _frequency(words: list[str], guessed: set[str]) -> str:
    """Letter that appears in the most remaining words; frequency breaks ties."""
    counts: Counter[str] = Counter()
    for word in words:
        counts.update(char for char in set(word) if char not in guessed)
    if counts:
        return max(counts, key=lambda char: (counts[char], -FREQ_INDEX[char]))
    for char in FREQ:
        if char not in guessed:
            return char
    return "e"


def _spell(word: str, guessed: set[str]) -> str:
    for char in word:
        if char not in guessed:
            return char
    return _frequency([], guessed)


def _build_easy4_policy(words: tuple[str, ...]) -> dict[tuple[int, int, int], str]:
    """Map (remaining-word bits, guessed-letter bits, lives) to the next letter.

    A guess is legal only when every word still in the set can be won with
    the lives that guess would leave. Among those guesses, take the letter
    that is in the most words.
    """
    alphabet = tuple(sorted(set("".join(words))))
    alpha_index = {char: index for index, char in enumerate(alphabet)}
    buckets: list[list[tuple[tuple[int, ...], int]]] = []
    for char in alphabet:
        groups: dict[tuple[int, ...], int] = {}
        for index, word in enumerate(words):
            positions = tuple(place for place, letter in enumerate(word) if letter == char)
            groups[positions] = groups.get(positions, 0) | (1 << index)
        buckets.append(list(groups.items()))

    @lru_cache(maxsize=None)
    def can_save_all(mask: int, guessed_bits: int, lives: int) -> bool:
        if lives <= 0:
            return False
        if mask & (mask - 1) == 0:
            return True
        letters = []
        for letter_index, groups in enumerate(buckets):
            if guessed_bits & (1 << letter_index):
                continue
            hits = 0
            for positions, bits in groups:
                if positions and (bits & mask):
                    hits += 1
                    break
            if hits:
                letters.append(letter_index)
        # Try common letters first so a safe frequency guess returns quickly.
        letters.sort(
            key=lambda letter_index: -sum(
                (bits & mask).bit_count()
                for positions, bits in buckets[letter_index]
                if positions
            )
        )
        for letter_index in letters:
            if _groups_are_safe(mask, guessed_bits, lives, letter_index):
                return True
        return False

    def _groups_are_safe(mask: int, guessed_bits: int, lives: int, letter_index: int) -> bool:
        next_guessed = guessed_bits | (1 << letter_index)
        for positions, bits in buckets[letter_index]:
            group = bits & mask
            if not group:
                continue
            next_lives = lives - 1 if positions == () else lives
            if not can_save_all(group, next_guessed, next_lives):
                return False
        return True

    def choose(mask: int, guessed_bits: int, lives: int) -> str:
        ranked: list[tuple[int, int, int]] = []
        for letter_index, char in enumerate(alphabet):
            if guessed_bits & (1 << letter_index):
                continue
            count = sum(
                (bits & mask).bit_count()
                for positions, bits in buckets[letter_index]
                if positions
            )
            if count:
                ranked.append((-count, FREQ_INDEX.get(char, 99), letter_index))
        ranked.sort()
        for _count, _order, letter_index in ranked:
            if _groups_are_safe(mask, guessed_bits, lives, letter_index):
                return alphabet[letter_index]
        if ranked:
            return alphabet[ranked[0][2]]
        return "e"

    policy: dict[tuple[int, int, int], str] = {}

    def walk(mask: int, guessed_bits: int, lives: int) -> None:
        key = (mask, guessed_bits, lives)
        if key in policy or lives <= 0 or mask & (mask - 1) == 0:
            return
        letter = choose(mask, guessed_bits, lives)
        policy[key] = letter
        letter_index = alpha_index[letter]
        next_guessed = guessed_bits | (1 << letter_index)
        for positions, bits in buckets[letter_index]:
            group = bits & mask
            if not group:
                continue
            next_lives = lives - 1 if positions == () else lives
            walk(group, next_guessed, next_lives)

    full = (1 << len(words)) - 1
    walk(full, 0, 6)
    can_save_all.cache_clear()
    return policy


def _load_easy4_policy(words: tuple[str, ...]) -> dict[tuple[int, int, int], str]:
    stamp = hashlib.sha256("\n".join(words).encode()).hexdigest()
    if POLICY_PATH.is_file():
        with POLICY_PATH.open("rb") as handle:
            saved = pickle.load(handle)
        if saved.get("stamp") == stamp and saved.get("lives") == 6:
            return saved["policy"]
    print("Building the 4-letter policy (once; saved for the next run)...", file=sys.stderr)
    policy = _build_easy4_policy(words)
    with POLICY_PATH.open("wb") as handle:
        pickle.dump({"stamp": stamp, "lives": 6, "policy": policy}, handle)
    print(f"Saved {len(policy)} 4-letter decisions to {POLICY_PATH.name}", file=sys.stderr)
    return policy


class MyBot:
    """Pick the next Hangman letter from public game state only."""

    def __init__(self) -> None:
        self._by_diff: dict[str, dict[int, tuple[str, ...]]] = {}
        self._all_by_len: dict[int, tuple[str, ...]] = {}
        combined: dict[int, list[str]] = {}
        for difficulty in ("easy", "medium", "hard"):
            words = _read_list(WORDS_DIR / f"{difficulty}.txt")
            grouped: dict[int, list[str]] = {}
            for word in words:
                grouped.setdefault(len(word), []).append(word)
                combined.setdefault(len(word), []).append(word)
            self._by_diff[difficulty] = {
                length: tuple(group) for length, group in grouped.items()
            }
        self._all_by_len = {length: tuple(group) for length, group in combined.items()}
        easy4 = self._by_diff["easy"].get(4, ())
        self._easy4 = easy4
        self._easy4_index = {word: index for index, word in enumerate(easy4)}
        self._easy4_alphabet = {char: index for index, char in enumerate(sorted(set("".join(easy4))))}
        self._easy4_policy = _load_easy4_policy(easy4) if easy4 else {}
        self._fallback: dict[int, tuple[str, ...]] | None = None
        self._cli_difficulty = _cli_difficulty(sys.argv[1:])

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

    def _pool(self, difficulty: str | None, length: int) -> tuple[str, ...]:
        if difficulty in self._by_diff:
            return self._by_diff[difficulty].get(length, ())
        return self._all_by_len.get(length, ())

    def _fallback_pool(self, length: int) -> tuple[str, ...]:
        if self._fallback is None:
            self._fallback = _load_fallback()
        return self._fallback.get(length, ())

    def _planned_easy4(self, candidates: list[str], guessed: set[str], lives: int) -> str | None:
        mask = 0
        for word in candidates:
            index = self._easy4_index.get(word)
            if index is None:
                return None
            mask |= 1 << index
        guessed_bits = 0
        for char in guessed:
            index = self._easy4_alphabet.get(char)
            if index is not None:
                guessed_bits |= 1 << index
        return self._easy4_policy.get((mask, guessed_bits, lives))

    @staticmethod
    def _usable(letter: str, guessed: set[str]) -> str:
        if len(letter) == 1 and letter.isalpha() and letter.lower() not in guessed:
            return letter.lower()
        for char in FREQ:
            if char not in guessed:
                return char
        return "e"


if __name__ == "__main__":
    raise SystemExit(run_cli(MyBot(), "egt23001"))
