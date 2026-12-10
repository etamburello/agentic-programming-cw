import requests

BASE_URL = "https://hangman-ex89.onrender.com"
TIMEOUT_SECONDS = 30


class HangmanClientError(Exception):
    """Raised when the Hangman HTTP API cannot complete a request."""


def _request(method, path, json_body=None, expected_status=None):
    url = f"{BASE_URL}{path}"
    try:
        response = requests.request(
            method,
            url,
            json=json_body,
            headers={"Accept": "application/json"},
            timeout=TIMEOUT_SECONDS,
        )
    except requests.Timeout as exc:
        raise HangmanClientError(
            f"Timed out connecting to Hangman server at {BASE_URL}"
        ) from exc
    except requests.RequestException as exc:
        raise HangmanClientError(
            f"Could not connect to Hangman server at {BASE_URL}: {exc}"
        ) from exc

    try:
        payload = response.json()
    except ValueError as exc:
        raise HangmanClientError(
            f"Server returned a non-JSON response (HTTP {response.status_code})"
        ) from exc

    if expected_status is not None and response.status_code != expected_status:
        message = payload.get("error") or f"Request failed with HTTP {response.status_code}"
        raise HangmanClientError(message)

    if not isinstance(payload, dict):
        raise HangmanClientError("Server returned JSON that was not an object")

    return payload


def create_game(difficulty):
    return _request(
        "POST",
        "/api/games",
        {"difficulty": difficulty},
        expected_status=201,
    )


def get_game(game_id):
    return _request("GET", f"/api/games/{game_id}", expected_status=200)


def make_guess(game_id, letter):
    return _request(
        "POST",
        f"/api/games/{game_id}/guess",
        {"letter": letter},
        expected_status=200,
    )


def display_state(state):
    print()
    print(f"Word:      {state.get('pattern', '')}")
    print(f"Remaining: {state.get('remaining_guesses', '?')}")
    guessed = state.get("guessed_letters") or []
    incorrect = state.get("incorrect_letters") or []
    print(f"Guessed:   {', '.join(guessed) if guessed else '(none)'}")
    print(f"Incorrect: {', '.join(incorrect) if incorrect else '(none)'}")
    print(f"Status:    {state.get('status', 'unknown')}")


def read_letter(guessed_letters):
    already_guessed = set(guessed_letters or [])
    while True:
        raw = input("Guess a letter: ").strip().lower()
        if len(raw) != 1 or not raw.isalpha():
            print("Enter a single letter A-Z.")
            continue
        if raw in already_guessed:
            print(f"You already guessed '{raw}'.")
            continue
        return raw


def main():
    difficulty = input("Difficulty [easy/medium/hard] (default easy): ").strip().lower()
    if difficulty == "":
        difficulty = "easy"
    if difficulty not in {"easy", "medium", "hard"}:
        print("Unknown difficulty. Using easy.")
        difficulty = "easy"

    print(f"Creating a new {difficulty} game...")
    created = create_game(difficulty)
    game_id = created.get("game_id")
    if not game_id:
        raise HangmanClientError("Create-game response did not include game_id")

    state = get_game(game_id)
    print(f"Game ID: {game_id}")
    display_state(state)

    while state.get("status") == "playing":
        letter = read_letter(state.get("guessed_letters"))
        state = make_guess(game_id, letter)
        display_state(state)

    word = state.get("word", "(not provided)")
    if state.get("status") == "won":
        print(f"\nYou won! The word was {word}.")
    elif state.get("status") == "lost":
        print(f"\nYou lost. The word was {word}.")
    else:
        print(f"\nGame ended with status {state.get('status')}.")


if __name__ == "__main__":
    try:
        main()
    except HangmanClientError as exc:
        print(f"Error: {exc}")
        raise SystemExit(1)
    except KeyboardInterrupt:
        print("\nGame cancelled.")
        raise SystemExit(1)
