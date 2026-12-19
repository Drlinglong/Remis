"""Assertions shared by offline prompt integration tests."""


def preferred_count(prompt, source, target):
    blocks = prompt.split("• Source: ")[1:]
    return sum(
        block.startswith(f"'{source}'\n")
        and any(f"  {label}: '{target}'" in block.splitlines()
                for label in ("Only then prefer", "Prefer for this sense"))
        for block in blocks
    )
