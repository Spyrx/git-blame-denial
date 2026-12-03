"""Emotional support for people who have used git blame."""

import argparse
import configparser
import datetime
import io
import os
from pathlib import Path
import random
import re
import subprocess
import sys
from dataclasses import dataclass


ALIASES = (
    "Some Idiot",
    "Legacy Developer",
    "Definitely Not Me",
    "Historical Artifact",
    "Previous Management",
    "A Younger, More Optimistic Developer",
    "The Requirements Department",
    "An Unsupervised Intern",
    "Unknown Suspect",
    "This Seemed Reasonable At The Time",
    "Approved By Someone, Probably",
    "The Sprint Deadline",
    "Past Me, That Bastard",
    "A Developer With Unreasonable Confidence",
    "The Acceptance Criteria Were Met",
    "A Series of Unfortunate Requirements",
    "Future Me's Problem",
    "The Guy Who Said 'Quick Fix'",
    "Technically It Worked",
    "An AI Agent From 2021",
    "Management Said Ship It",
    "The Architect Formerly Known As Competent",
    "The Developer I Used To Respect",
)

SUPPORT_MESSAGES = (
    "Remember, requirements were different back then.",
    "You were doing your best. Allegedly.",
    "This implementation was approved by someone.",
    "At least it compiled.",
    "Technical debt is just experience with interest.",
    "Personal growth is realizing you were the legacy developer all along."
)

EXPLANATIONS = (
    "A temporal anomaly must have written this.",
    "The keyboard was clearly acting on its own.",
    "This was secretly authored by a very persuasive rubber duck.",
    "The code passed all tests. There were no tests.",
    "The requirements were technically fulfilled.",
    "This was supposed to be temporary.",
    "Nobody expected this code to survive this long.",
    "The architecture was correct in a different timeline.",
    "The sprint ended before the developer's conscience kicked in.",
    "This was written before we discovered consequences.",
    "The developer has since entered witness protection.",
    "A code review was scheduled. Spiritually.",
    "The implementation was optimized for immediate employment.",
    "The original author has declined to comment.",
    "The technical debt was considered an investment.",
    "The developer misunderstood 'minimum viable product' as 'minimum viable judgment'.",
)

HEADER = re.compile(rb"^([0-9a-f]{40}|[0-9a-f]{64}) (\d+) (\d+)(?: \d+)?$")


@dataclass
class BlameLine:
    commit: bytes
    original_line: int
    line: int
    author: str
    email: str
    timestamp: int
    timezone: str
    source: bytes


def decode(value):
    return value.decode("utf-8", errors="surrogateescape")


def git(*args):
    env = os.environ.copy()
    env["GIT_OPTIONAL_LOCKS"] = "0"
    return subprocess.run(
        ["git", *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env
    )


def parse_blame(data):
    """Parse Git's line porcelain, keeping attribution and source bytes intact."""
    lines = iter(io.BytesIO(data))
    result = []
    for header in lines:
        match = HEADER.fullmatch(header.rstrip(b"\n"))
        if not match:
            raise ValueError("unexpected git blame header")
        metadata = {}
        for line in lines:
            if line.startswith(b"\t"):
                try:
                    result.append(
                        BlameLine(
                            commit=match.group(1),
                            original_line=int(match.group(2)),
                            line=int(match.group(3)),
                            author=decode(metadata[b"author"]),
                            email=decode(metadata[b"author-mail"]).strip("<>"),
                            timestamp=int(metadata[b"author-time"]),
                            timezone=decode(metadata[b"author-tz"]),
                            source=line[1:],
                        )
                    )
                except (KeyError, ValueError) as exc:
                    raise ValueError("incomplete git blame attribution") from exc
                break
            key, _, value = line.rstrip(b"\n").partition(b" ")
            metadata[key] = value
        else:
            raise ValueError("missing source line in git blame output")
    return result


def read_config():
    config = configparser.ConfigParser(interpolation=None)
    path = Path.home() / ".git-blame-denial.ini"
    if path.exists():
        with path.open(encoding="utf-8") as file:
            config.read_file(file)
    return config


def git_config(key):
    result = git("config", "--get", key)
    if result.returncode == 1 and not result.stderr:
        return ""
    if result.returncode:
        raise RuntimeError(decode(result.stderr).strip() or f"git config failed: {key}")
    return decode(result.stdout).rstrip("\r\n")


def identity(config):
    name = config.get("identity", "name", fallback=None)
    emails = config.get("identity", "emails", fallback=None)
    if name is None:
        name = git_config("user.name")
    if emails is None:
        emails = git_config("user.email")
    return name.strip().casefold(), {
        email.strip().casefold() for email in emails.split(",") if email.strip()
    }


def select_alias(config, args):
    preferred = config.get("aliases", "preferred", fallback="").strip()
    rotate = config.getboolean("aliases", "rotate", fallback=True)
    if args.alias is not None:
        alias = args.alias
    elif args.random or rotate:
        alias = random.choice(ALIASES + ((preferred,) if preferred else ()))
    else:
        alias = preferred or ALIASES[0]
    if not alias.strip() or "\n" in alias or "\r" in alias:
        raise ValueError("replacement alias must be nonempty and fit on one line")
    return alias


def is_current_user(line, name, emails):
    return bool(name and line.author.strip().casefold() == name) or (
        line.email.strip().casefold() in emails
    )


def render(lines, name, emails, alias):
    output = bytearray()
    width = len(str(max((line.line for line in lines), default=0)))
    for line in lines:
        matched = is_current_user(line, name, emails)
        author = alias if matched else line.author
        offset = line.timezone
        if not re.fullmatch(r"[+-]\d{4}", offset):
            raise ValueError("invalid timezone in git blame output")
        minutes = int(offset[1:3]) * 60 + int(offset[3:5])
        if offset[0] == "-":
            minutes = -minutes
        zone = datetime.timezone(datetime.timedelta(minutes=minutes))
        date = datetime.datetime.fromtimestamp(line.timestamp, zone)
        prefix = (
            f"{decode(line.commit)} ({author} {date:%Y-%m-%d %H:%M:%S} "
            f"{offset} {line.line:>{width}}) "
        )
        output.extend(prefix.encode("utf-8", errors="surrogateescape"))
        output.extend(line.source)
    return bytes(output)


def extras(lines, name, emails, support, denial_level, report):
    total = len(lines)
    authored = sum(is_current_user(line, name, emails) for line in lines)
    messages = []
    if authored and denial_level >= 2:
        messages.append(f"Explanation: {random.choice(EXPLANATIONS)}")
    if authored and (support or denial_level == 3):
        if denial_level == 3:
            messages.append("The evidence has entered the room. Stay strong.")
        messages.append(random.choice(SUPPORT_MESSAGES))
    if authored * 2 > total:
        messages.append("WARNING: You are the primary suspect.")
    if report:
        percentage = authored * 100 / total if total else 0
        if not authored:
            verdict = "The evidence points elsewhere."
        elif authored * 2 > total:
            verdict = "Unfortunately, the evidence is overwhelming."
        else:
            verdict = "The evidence is inconclusive. Probably."
        messages.extend((
            f"Total lines analyzed: {total}",
            f"Lines attributed to you: {authored}",
            f"Responsibility: {percentage:.1f}%",
            f"Verdict: {verdict}",
        ))
    return "\n".join(messages)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="The code remembers. You don't have to."
    )
    parser.add_argument("file", help="file to blame")
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--alias", help="use this replacement name")
    options.add_argument("--random", action="store_true", help="rotate aliases")
    options.add_argument("--truth", action="store_true", help="face the truth")
    parser.add_argument("--support", action="store_true", help="offer emotional support")
    parser.add_argument("--denial", type=int, choices=(1, 2, 3), help="set denial level")
    parser.add_argument("--report", action="store_true", help="show a responsibility report")
    args = parser.parse_args(argv)
    try:
        result = git("blame", *([] if args.truth else ["--line-porcelain"]), "--", args.file)
        if result.returncode:
            sys.stderr.buffer.write(result.stderr)
            return result.returncode if result.returncode > 0 else 1
        if args.truth:
            sys.stdout.buffer.write(result.stdout)
        else:
            config = read_config()
            name, emails = identity(config)
            alias = select_alias(config, args)
            lines = parse_blame(result.stdout)
            output = render(lines, name, emails, alias)
            if args.support or args.denial is not None or args.report:
                extra = extras(lines, name, emails, args.support, args.denial or 1, args.report)
                if extra:
                    if output and not output.endswith(b"\n"):
                        output += b"\n"
                    output += (extra + "\n").encode("utf-8")
            sys.stdout.buffer.write(output)
        return 0
    except (OSError, configparser.Error, RuntimeError, ValueError, OverflowError) as exc:
        print(f"git-blame-denial: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
