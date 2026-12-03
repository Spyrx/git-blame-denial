# git-blame-denial

### The code remembers. You don't have to.

Have you ever opened a file, stared at the implementation, and thought:

> "What absolute moron wrote this garbage?"

Only to run `git blame` and discover...

**It was you.**

Again.

Well, congratulations! Your problems are over.*

\* Your problems are absolutely not over.

## Introducing Git Blame Denial™

The world's least necessary Git utility.

`git-blame-denial` is a lightweight wrapper around `git blame` that replaces your name with someone more deserving of criticism.

Like "Some Idiot."

Or "Legacy Developer."

Or "Previous Management."

Because sometimes accountability is important.

And sometimes it's 4:47 PM on a Friday.

## Installation

Clone the repository and install locally:

```bash
pip install -e .
```

## Usage

Instead of:

```bash
git blame ExampleService.cs
```

Run:

```bash
git-blame-denial ExampleService.cs
```

### Before

```text
Your Name    public ExampleResult GetExample(ExampleRequest request)
Your Name    {
Your Name        // questionable decisions
Your Name    }
```

### After

```text
Some Idiot    public ExampleResult GetExample(ExampleRequest request)
Some Idiot    {
Some Idiot        // questionable decisions
Some Idiot    }
```

Much better.

## Features

### 🎭 Plausible Deniability

```bash
git-blame-denial ExampleService.cs --alias "Legacy Developer"
```

Perfect for developers who have grown professionally but whose commit histories have not.

### 🧠 Emotional Support

```bash
git-blame-denial ExampleService.cs --support
```

When your code appears, receive a randomly chosen supportive message.

### Denial Levels

```bash
git-blame-denial ExampleService.cs --denial 2
```

Level 1 replaces your name, just like the normal output. Level 2 adds a
ridiculous explanation, and level 3 adds dramatic commentary and emotional
support. Combine these with `--alias` or `--random` if you like.

### 💀 Self-Own Detection

```bash
git-blame-denial ExampleService.cs --report
```

The report follows the blame output with the total lines analyzed, your line
count, responsibility percentage, and a verdict. With `--report`, `--support`,
or `--denial`, a warning appears if you authored more than half the lines.
Empty files report 0% responsibility.

### 🔎 Truth Mode

For developers experiencing an unexpected moment of personal growth:

```bash
git-blame-denial ExampleService.cs --truth
```

Displays the original Git attribution exactly, even when combined with the
optional humor flags.

We don't recommend it.

### Identity

By default, the tool matches your Git `user.name` or `user.email`. To override
either, create `~/.git-blame-denial.ini`:

```ini
[identity]
name = Your Name
emails = you@example.com, old@example.com

[aliases]
preferred = Legacy Developer
rotate = false
```

Names and email addresses are matched case-insensitively. Identity settings
affect the replacement, support messages, warning, and report.

## Frequently Asked Questions

**Q: Does this actually change Git history?**

No.

We're irresponsible, not monsters.

**Q: Will this improve my code?**

Absolutely not.

**Q: Will this improve my mental health?**

Results may vary.

**Q: Can I use this in production?**

Why are you running Git blame in production?

**Q: Is this enterprise-ready?**

No.

**Q: Does it support AI-generated code?**

Yes. AI is an excellent scapegoat.

**Q: Who wrote this?**

Some Idiot.

## Philosophy

Software engineering is a journey.

Sometimes you look back at your earlier work and appreciate how much you've learned.

Other times you look back and wonder whether you suffered a traumatic head injury.

Both experiences are valid.

This tool celebrates personal growth by allowing you to pretend somebody else made your mistakes.

## Disclaimer

This software does not modify Git history.

It does not alter commit attribution.

It does not absolve you of responsibility.

It does not fix your code.

It does, however, make `git blame` slightly less emotionally devastating.

## License

MIT.

Because charging money for this would be embarrassing.
