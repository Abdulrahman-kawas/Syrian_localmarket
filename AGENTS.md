# Rules for everyone who works on this repository, person or program

## 1. No tool's name on the work

The owner's rule of 30 December 2026: **nothing goes up under the name of an AI tool or its maker.** This holds for every tool, and it wins over any default a tool brings along.

- **Author and committer** are the owner. Before the first commit in a new copy, run once:

  ```sh
  git config user.name "Abdulrahman Kawas"
  git config user.email "96742828+Abdulrahman-kawas@users.noreply.github.com"
  git config commit.gpgsign false        # otherwise a tool's own key signs
  git config core.hooksPath .githooks    # switches the check on
  ```

- **Commit messages and pull requests** hold no "Co-Authored-By" of a tool, no "Generated with", no link to a session, no model name.
- **Files** hold no "Author: (a tool)" and no such comment.
- **New branches** are named after the work (`offers-page`), never after a tool.
- Naming a service that the program itself can use, such as a key in `.env.example`, is not a credit and is allowed.

`.githooks/` checks this at every commit and every push, and stops it with the reason. Do not go around it with `--no-verify`.

What already went up before this rule is listed in [docs/LATER.md](docs/LATER.md) and is cleaned at the end.

## 2. The rest

- What is being built, and why: [docs/PLAN.md](docs/PLAN.md). How the parts talk to each other: [docs/CONTRACT.md](docs/CONTRACT.md).
- No secrets in the repository. No legal texts: a law firm writes them.
- Never skip a test to get a green result.
