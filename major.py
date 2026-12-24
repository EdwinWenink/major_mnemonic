"""Flash cards for practising the Major mnemonic system.

The 00-99 mapping is stored in mapping.json next to this script; use `export` to
print it as a Markdown table for pasting into a note.
Your own cards (description, number, mnemonic) are stored in major_cards.json next
to this script (gitignored, since they may hold private numbers).

Usage:
    python major.py              interactive menu
    python major.py add          add a card
    python major.py quiz [MODE]  quiz your cards: description, mnemonic or both → number
    python major.py list         list your cards
    python major.py edit [N]     edit card N (asks which if omitted)
    python major.py delete       delete a card
    python major.py map          show the 00-99 mapping
    python major.py map 23 naam  set one mapping entry
    python major.py fill         fill in empty mapping entries one by one
    python major.py drill        quiz the 00-99 mapping itself
    python major.py export [FILE] print the mapping as a Markdown table (or write FILE)

Options: --cards PATH (default: $MAJOR_CARDS or ./major_cards.json next to this script)
         --mapping PATH (default: $MAJOR_MAPPING or ./mapping.json next to this script)
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_MAPPING = Path(os.environ.get("MAJOR_MAPPING", HERE / "mapping.json"))
DEFAULT_CARDS = Path(os.environ.get("MAJOR_CARDS", HERE / "major_cards.json"))
KEYS = [str(i) for i in range(1, 10)] + [f"{i:02d}" for i in range(100)]
MAX_BOX = 5


# --------------------------------------------------------------------------- mapping


class Mapping:
    """The 1-9 / 00-99 words, stored as a flat {number: word} JSON object."""

    def __init__(self, path: Path):
        self.path = path
        self.words: dict[str, str] = {k: "" for k in KEYS}
        if path.exists():
            self.words.update(json.loads(path.read_text(encoding="utf-8")))

    def get(self, key: str) -> str:
        return self.words.get(key, "")

    def set(self, key: str, word: str) -> None:
        if key not in self.words:
            raise KeyError(f"'{key}' is not a valid entry (use 1-9 or 00-99)")
        self.words[key] = word.strip()
        self.save()

    def save(self) -> None:
        data = {k: self.words[k] for k in KEYS}
        self.path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def to_markdown(self) -> str:
        w = max(len("Word / Image"), *(len(v) for v in self.words.values()))
        n = len("Number")

        def row(a: str, b: str, c: str, d: str) -> str:
            return f"| {a:<{n}} | {b:<{w}} | {c:<{n}} | {d:<{w}} |"

        table = [
            row("Number", "Word / Image", "Number", "Word / Image"),
            f"|:{'-' * n}:|{'-' * (w + 2)}|:{'-' * n}:|{'-' * (w + 2)}|",
        ]
        for i in range(0, len(KEYS), 2):
            a = KEYS[i]
            b = KEYS[i + 1] if i + 1 < len(KEYS) else ""
            table.append(row(a, self.words[a], b, self.words.get(b, "")))
        return "\n".join(table) + "\n"

    def show(self) -> None:
        filled = sum(1 for v in self.words.values() if v)
        print(f"Mapping: {filled}/{len(KEYS)} filled\n")
        for i in range(0, len(KEYS), 5):
            print("  ".join(f"{k:>2} {self.words[k] or '·':<12}" for k in KEYS[i : i + 5]))


def normalize_key(s: str) -> str:
    s = s.strip()
    if s.isdigit() and len(s) == 1 and s != "0":
        return s
    if s.isdigit() and len(s) == 2:
        return s
    if s == "0":
        return "00"
    raise KeyError(f"'{s}' is not a valid entry (use 1-9 or 00-99)")


def chunks(digits: str) -> list[str]:
    """Split a number into 2-digit chunks; a trailing odd digit becomes a 1-9 entry."""
    parts = [digits[i : i + 2] for i in range(0, len(digits), 2)]
    if parts and len(parts[-1]) == 1 and parts[-1] == "0":
        parts[-1] = "00"  # no single-digit 0 entry; best effort
    return parts


def suggest(mapping: Mapping, digits: str, offer_fill: bool = True) -> None:
    """Show the mapped words for each chunk, offering to fill in missing ones."""
    print("Chunks:")
    for c in chunks(digits):
        word = mapping.get(c)
        if word:
            print(f"  {c:>2} → {word}")
        elif offer_fill:
            new = input(f"  {c:>2} → (no word yet; enter one or leave blank) ").strip()
            if new:
                mapping.set(c, new)
                print(f"       saved '{new}' for {c}")
        else:
            print(f"  {c:>2} → ·")


# --------------------------------------------------------------------------- cards


def digits_only(s: str) -> str:
    return re.sub(r"\D", "", s)


def load_cards(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def save_cards(path: Path, cards: list[dict]) -> None:
    path.write_text(json.dumps(cards, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def ask(prompt: str) -> str:
    try:
        return input(prompt).strip()
    except EOFError:
        print()
        sys.exit(0)


def cmd_add(cards_path: Path, mapping: Mapping) -> None:
    desc = ask("Description (e.g. Edwin's phone number): ")
    number = ask("Number: ")
    digits = digits_only(number)
    if not desc or not digits:
        print("Description and a number with digits are required.")
        return
    suggest(mapping, digits)
    mnemonic = ask("Mnemonic: ")
    cards = load_cards(cards_path)
    cards.append({"description": desc, "number": number, "mnemonic": mnemonic})
    save_cards(cards_path, cards)
    print(f"Saved card #{len(cards)}.")


def cmd_list(cards_path: Path) -> None:
    cards = load_cards(cards_path)
    if not cards:
        print(f"No cards yet ({cards_path}).")
        return
    for i, c in enumerate(cards, 1):
        b = boxes(c)
        box = f"desc box {b['description']}, mnem box {b['mnemonic']}"
        print(f"{i:>3}. {c['description']}: {c['number']}  [{box}]")
        print(f"     {c['mnemonic']}")


def cmd_edit(cards_path: Path, mapping: Mapping, which: str = "") -> None:
    cards = load_cards(cards_path)
    if not cards:
        print(f"No cards yet ({cards_path}).")
        return
    if not which:
        cmd_list(cards_path)
        which = ask("Edit which card? (blank to cancel) ")
    if not (which.isdigit() and 1 <= int(which) <= len(cards)):
        if which:
            print(f"No card #{which}.")
        return
    card = cards[int(which) - 1]
    print("Press Enter to keep the current value.")
    desc = ask(f"Description [{card['description']}]: ") or card["description"]
    number = ask(f"Number [{card['number']}]: ") or card["number"]
    if not digits_only(number):
        print("The number needs at least one digit; nothing changed.")
        return
    number_changed = digits_only(number) != digits_only(card["number"])
    if number_changed:
        suggest(mapping, digits_only(number))
    mnemonic = ask(f"Mnemonic [{card['mnemonic']}]: ") or card["mnemonic"]
    if number_changed or mnemonic != card["mnemonic"]:
        # what you need to remember changed, so start the progress over
        card["boxes"] = {d: 1 for d in DIRECTIONS}
        card.pop("box", None)
    card.update(description=desc, number=number, mnemonic=mnemonic)
    save_cards(cards_path, cards)
    print(f"Saved card #{which}.")


def cmd_delete(cards_path: Path) -> None:
    cmd_list(cards_path)
    cards = load_cards(cards_path)
    if not cards:
        return
    choice = ask("Delete which number? (blank to cancel) ")
    if choice.isdigit() and 1 <= int(choice) <= len(cards):
        removed = cards.pop(int(choice) - 1)
        save_cards(cards_path, cards)
        print(f"Deleted '{removed['description']}'.")


DIRECTIONS = ("description", "mnemonic")


def boxes(card: dict) -> dict[str, int]:
    """Per-direction Leitner boxes (migrates the old single 'box' field)."""
    old = card.pop("box", 1)
    return card.setdefault("boxes", {d: old for d in DIRECTIONS})


def pick(items: list[tuple[dict, str]]) -> tuple[dict, str]:
    """Leitner-style weighting: items in lower boxes come up more often."""
    weights = [2 ** (MAX_BOX - boxes(c)[d]) for c, d in items]
    return random.choices(items, weights=weights)[0]


def cmd_quiz(cards_path: Path, mapping: Mapping, mode: str = "both") -> None:
    cards = load_cards(cards_path)
    directions = DIRECTIONS if mode == "both" else (mode,)
    items = [(c, d) for c in cards for d in directions if c[d]]
    if not items:
        print("No cards to quiz yet. Add one first.")
        return
    print(f"Quiz: {mode} → number. Separators are ignored. Blank shows the answer, q quits.\n")
    right = total = 0
    last = None
    while True:
        card, direction = pick(items)
        if len(items) > 1 and (card, direction) == last:
            continue  # don't ask the same thing twice in a row
        last = (card, direction)
        b = boxes(card)
        if direction == "description":
            print(f"» {card['description']}")
        else:
            print(f"» Mnemonic: {card['mnemonic']}")
        answer = ask("  Number: ")
        if answer.lower() == "q":
            break
        total += 1
        if answer and digits_only(answer) == digits_only(card["number"]):
            right += 1
            b[direction] = min(b[direction] + 1, MAX_BOX)
            print(f"  ✓ Correct! ({direction} box {b[direction]})")
        else:
            b[direction] = 1
            print(f"  ✗ It is {card['number']}")
        if direction == "description":
            print(f"  Mnemonic: {card['mnemonic'] or '(none)'}")
        else:
            print(f"  ({card['description']})")
        suggest(mapping, digits_only(card["number"]), offer_fill=False)
        print()
        save_cards(cards_path, cards)
    if total:
        print(f"Score: {right}/{total}")


# --------------------------------------------------------------------------- mapping cmds


def cmd_fill(mapping: Mapping) -> None:
    empty = [k for k in KEYS if not mapping.get(k)]
    print(f"{len(empty)} empty entries. Enter a word, blank to skip, q to quit.\n")
    for k in empty:
        word = ask(f"{k:>2}: ")
        if word.lower() == "q":
            break
        if word:
            mapping.set(k, word)


def cmd_drill(mapping: Mapping) -> None:
    filled = [k for k in KEYS if mapping.get(k)]
    if not filled:
        print("The mapping is still empty; use 'fill' first.")
        return
    print("Give the word for each number (or the number for each word). q quits.\n")
    right = total = 0
    while True:
        k = random.choice(filled)
        word = mapping.get(k)
        if random.random() < 0.5:
            answer, expected = ask(f"{k:>2} → "), word
            ok = answer.lower() == word.lower()
        else:
            answer, expected = ask(f"{word} → "), k
            ok = answer == k
        if answer.lower() == "q":
            break
        total += 1
        right += ok
        print("  ✓" if ok else f"  ✗ {expected}")
    if total:
        print(f"Score: {right}/{total}")


def cmd_export(mapping: Mapping, out: Path | None) -> None:
    table = mapping.to_markdown()
    if out:
        out.write_text(table, encoding="utf-8")
        print(f"Wrote table to {out}")
    else:
        print(table, end="")


def cmd_map(mapping: Mapping, args: list[str]) -> None:
    if not args:
        mapping.show()
        return
    try:
        key = normalize_key(args[0])
    except KeyError as e:
        sys.exit(str(e))
    if len(args) == 1:
        print(f"{key} → {mapping.get(key) or '(empty)'}")
    else:
        mapping.set(key, " ".join(args[1:]))
        print(f"{key} → {mapping.get(key)} (saved)")


# --------------------------------------------------------------------------- main

MENU = {
    "a": ("add a card", "add"),
    "q": ("quiz cards", "quiz"),
    "l": ("list cards", "list"),
    "e": ("edit a card", "edit"),
    "d": ("delete a card", "delete"),
    "m": ("show mapping", "map"),
    "s": ("set a mapping entry", "set"),
    "f": ("fill empty mapping entries", "fill"),
    "r": ("drill the mapping", "drill"),
    "t": ("export mapping as Markdown table", "export"),
    "x": ("exit", "exit"),
}


def run(command: str, extra: list[str], cards_path: Path, mapping_path: Path) -> None:
    mapping = Mapping(mapping_path)
    if command == "add":
        cmd_add(cards_path, mapping)
    elif command == "quiz":
        if extra:
            mode = extra[0]
        else:
            choice = ask("Quiz from (d)escription, (m)nemonic or (b)oth? [b] ").lower()
            mode = {"d": "description", "m": "mnemonic"}.get(choice[:1], "both")
        if mode not in (*DIRECTIONS, "both"):
            sys.exit("Quiz mode must be description, mnemonic or both")
        cmd_quiz(cards_path, mapping, mode)
    elif command == "list":
        cmd_list(cards_path)
    elif command == "edit":
        cmd_edit(cards_path, mapping, extra[0] if extra else "")
    elif command == "delete":
        cmd_delete(cards_path)
    elif command == "map":
        cmd_map(mapping, extra)
    elif command == "set":
        key = ask("Number (1-9, 00-99): ")
        word = ask("Word: ")
        cmd_map(mapping, [key, word] if word else [key])
    elif command == "fill":
        cmd_fill(mapping)
    elif command == "drill":
        cmd_drill(mapping)
    elif command == "export":
        cmd_export(mapping, Path(extra[0]) if extra else None)


def main() -> None:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure:
        reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Major system flash cards")
    parser.add_argument(
        "command",
        nargs="?",
        choices=["add", "quiz", "list", "edit", "delete", "map", "fill", "drill", "export"],
    )
    parser.add_argument(
        "extra",
        nargs="*",
        help="quiz: [description|mnemonic|both]; edit: [N]; map: NUMBER [WORD]; export: [FILE]",
    )
    parser.add_argument("--cards", type=Path, default=DEFAULT_CARDS)
    parser.add_argument("--mapping", type=Path, default=DEFAULT_MAPPING)
    args = parser.parse_args()

    if args.command:
        run(args.command, args.extra, args.cards, args.mapping)
        return
    while True:
        print()
        for key, (label, _) in MENU.items():
            print(f"  [{key}] {label}")
        choice = ask("> ").lower()
        if choice not in MENU or MENU[choice][1] == "exit":
            if choice in ("x", "exit", ""):
                return
            continue
        print()
        run(MENU[choice][1], [], args.cards, args.mapping)


if __name__ == "__main__":
    main()
