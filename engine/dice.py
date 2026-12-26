"""Dice. All randomness lives here. The LLM never rolls."""
import secrets


def roll_int(min_value: int, max_value: int) -> int:
    """Uniform integer in [min_value, max_value] from the OS RNG."""
    return min_value + secrets.randbelow(max_value - min_value + 1)


def roll_d20() -> int:
    return roll_int(1, 20)


def roll_expression(expression: str) -> dict:
    """Roll a tiny dice language: '1d6', '2d4+1', '1d8-1', or a plain number."""
    text = str(expression).strip().lower()
    modifier = 0
    for sign in ("+", "-"):
        if sign in text[1:]:
            head, tail = text.rsplit(sign, 1)
            text = head
            modifier = int(tail) * (1 if sign == "+" else -1)
            break
    if "d" in text:
        count, sides = text.split("d", 1)
        count = int(count or 1)
        rolls = [roll_int(1, int(sides)) for _ in range(count)]
    else:
        rolls = [int(text)]
    return {"expr": expression, "rolls": rolls, "modifier": modifier, "total": sum(rolls) + modifier}


def tier_for(d20: int, total: int, dc: int) -> str:
    """5e Lite with PbtA-style tiers.

    Nat 20 and Nat 1 override the total. Otherwise: meet the DC for a clean
    success, miss by 1-3 for a partial success, miss by 4+ for a hard fail.
    """
    if d20 == 20:
        return "crit_success"
    if d20 == 1:
        return "crit_fail"
    if total >= dc:
        return "success"
    if dc - total <= 3:
        return "partial"
    return "fail"
