# Second Read

**Give your AI a claim, a pile of sources, or a decision you’re about to make. Get back the evidence that could change your mind.**

## Paste this into your AI

```text
Install https://github.com/ahammadshibil/second-read in this project.
Follow the README. Use all three skills and the review harness on the
included example, then show me how to run Second Read on my own files.
```

Once installed, try **“Use Second Read on this report. Which claim changes the decision?”** In Codex you can also use `$second-read`. In Claude Code use `/second-read`.

Your assistant needs repository access and permission to write project files for a persistent install. The offline harness uses Python 3.10+ with no third-party packages. A chat that can only read links can still use the three skills in the current conversation.

### Setup instructions for AI assistants

When the user asks to install, work in their target project. Use the current project by default. Keep the installation project-local unless the user asks for a personal installation.

1. Obtain a clean checkout with `git clone --depth 1 https://github.com/ahammadshibil/second-read.git` in a temporary directory, or extract the [ZIP](https://github.com/ahammadshibil/second-read/archive/refs/heads/main.zip). Inspect [install.py](install.py) and [the harness](skills/second-read/scripts/review.py) before running them.
2. From the **target project**, run the command below for your host. Replace `<checkout>` with the absolute path to the downloaded repo. Use `python3` or `py -3` if needed. Choose one destination. For another Agent Skills host, substitute its documented project skills directory.

| Host | Command |
| --- | --- |
| [Codex](https://learn.chatgpt.com/docs/build-skills), [Gemini CLI](https://geminicli.com/docs/cli/skills/) or [GitHub Copilot](https://docs.github.com/en/copilot/reference/customization-cheat-sheet) | `python -I "<checkout>/install.py" .agents/skills` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `python -I "<checkout>/install.py" .claude/skills` |

3. The installer copies the three skills and the [Second Read command](skills/second-read/SKILL.md), including the harness, license and synthetic examples. It skips identical files and stops on conflicting files. Respect any conflict. Verify the installed demo reports `3/3 files passed` and `Range 40`.
4. Read the installed `second-read/SKILL.md` and its three companions directly so you can use them immediately. Apply them to the user's material or [the example](examples/case.json). For the example, explain how answer C can pass the quote check and still be wrong. Report the destination, checks actually run, and how to invoke the command. If the host caches its skill list, mention that a fresh session may be needed for discovery.

**Limited access.** If you can write files but cannot run Python, copy the four folders under [skills/](skills/) together, preserving existing files. Copy `examples/` and `LICENSE` into the installed `second-read/` folder. Explain that the harness remains untested. If persistent installation is unavailable, read the linked skills below and apply them in this chat. Say what ran and what remains unavailable. If you cannot open GitHub, ask for the ZIP.

## What the example shows

A team reports 40% fewer picking errors. The weekly digest repeats it. Should you roll out the pilot?

| Order audit | Orders with errors | Orders checked | Error rate |
| --- | ---: | ---: | ---: |
| Before | 10 | 1,000 | 1% |
| During | 6 | 600 | 1% |

The error count fell 40%. So did order volume. The rate stayed flat. Both reports come from **one audit**. Before rolling out, ask whether the pilot improved anything at comparable volume.

That’s the whole workflow. Three plain Markdown skills run in the AI you already use. An optional Python tool checks quotes and compares answers locally. No new account, model API key, or packages required.

## Try it in a chat

Open a skill below, paste its contents into your assistant, and add your material. You can also attach the file. Use only material you’re comfortable sharing with that assistant.

| Start with | Ask | What you get |
| --- | --- | --- |
| [Check a claim](skills/check-claim/SKILL.md) | “Did the pilot cut the error rate by 40%?” | A verdict, exact evidence, arithmetic, and a sentence you can defend |
| [Trace provenance](skills/trace-provenance/SKILL.md) | “Are these three independent results? Who did the work?” | The original records, shared sources, ownership questions, and gaps |
| [Risk inversion](skills/risk-inversion/SKILL.md) | “Should we roll this out? What would change the call?” | The strongest case each way and a check that distinguishes them |

Each of the three individual skills follows the [Agent Skills format](https://agentskills.io/specification) and works on its own. The `second-read` command uses all three together.

## Would your AI give the same answer twice?

Run this example from the repo root with Python 3.10+.

```sh
python review.py examples/case.json examples/a.json examples/b.json examples/c.json
```

```text
a.json | contradicted | sources log
b.json | contradicted | sources log, update
c.json | supported | sources digest
3/3 files passed the format and quote checks.
Verdicts | contradicted 2, supported 1
Sources cited in some answers only | digest, log, update
Numeric answers | 3/3 valid files
Min 0 | Max 40 | Range 40
```

All three answers are hand-written examples. [Answer C](examples/c.json) is deliberately wrong. Its quote is real, but the digest says nothing about the denominator. **An exact quote can still support a bad inference.** Use disagreement to find what to reread.

### Compare your own runs

1. Copy [the case](examples/case.json) into a new `local/` folder as `case.json`. Give it one claim and a map of source IDs to text. Keep `metric` only if you want a number. Define its unit and direction.
2. Run `python review.py local/case.json`. Paste the printed prompt into three fresh chats. For a repeatability check, keep the model, settings, and tools fixed. Record them alongside your answers.
3. Save each raw JSON reply in `local/` as `a.json`, `b.json`, or `c.json`. Leave a failed run’s file missing and include its path in the command.

```sh
python review.py local/case.json local/a.json local/b.json local/c.json
```

One answer works too. The script makes no network requests. It checks the prompt ID, verdict, source IDs, and exact quote text. It shows missing or invalid files and exits nonzero if any fail. It calculates a range only with at least two numeric values. A missing value never becomes zero.

The ID changes with the case or prompt. It cannot authenticate a run or detect copied responses in different files. Check the reasoning, units, independence, and original documents yourself. Run the offline tests with `python -m unittest -v`.

## Where the ideas came from

[Assay](https://github.com/ahammadshibil/assay) inspired the distinction between finding a source and establishing a claim. [Triplicate](https://github.com/ahammadshibil/triplicate) inspired fixing the input, reporting failures, and showing the spread. [AutoNext](https://github.com/ahammadshibil/autonext) contributed the idea of judging decisions with evidence available at the time.

We also drew on [FActScore](https://github.com/shmsw25/FActScore) for breaking prose into checkable claims, [SciFact](https://github.com/allenai/scifact) for linking verdicts to passages, and [ALCE](https://github.com/princeton-nlp/ALCE) for checking the contribution of each citation. This repo contains original instructions, code, and synthetic examples. It runs none of those projects or their benchmarks.

[MIT license](LICENSE)
