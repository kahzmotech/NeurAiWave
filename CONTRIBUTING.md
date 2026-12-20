# Contributing

Thank you for helping. You do not need to be a programmer: clear bug reports, translations of
confusing wording, and tests on other distributions help a lot.

## Ways to help

| You | Good first step |
|---|---|
| Use Linux | Install it, then send a [distribution report](https://github.com/kahzmotech/NeurAiWave/issues/new?template=distribution.yml). KDE, sway, Hyprland and ARM are untested |
| Found a problem | Send a [bug report](https://github.com/kahzmotech/NeurAiWave/issues/new?template=bug.yml) with the output of `neuraiwave doctor` |
| Work in health or research | Check the [evidence](docs/EVIDENCE.md) and the [study plan](docs/RESEARCH.md), and open an issue for each mistake |
| Know security | Read the [security model](docs/THREAT_MODEL.md) and [report privately](SECURITY.md) |
| Write code | Look for [good first issues](https://github.com/kahzmotech/NeurAiWave/labels/good%20first%20issue), or describe your idea in an issue first |
| Write or translate | Tell us which sentence was hard to understand |

## Never share health data

Do not put data folders, backups, reports or study files in issues or pull requests, not even
your own. Use the demo for pictures.

## Set up

```bash
./run.py doctor
```

```bash
./run.py demo
```

```bash
python3 tests/run.py
```

Packages are in [docs/INSTALL.md](docs/INSTALL.md#packages-by-hand). There is no build step and no
pip dependency. Tests need no root, network, screen or real keyboard.

To run your copy as the real background agent, while the installed one is stopped:

```bash
systemctl --user stop neuraiwave-agent
```

```bash
NEURAIWAVE_DATA=/tmp/naw-test ./run.py agent
```

[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) explains how the parts fit together.

## Your first change

1. Press **Fork** on GitHub, then clone your copy.
2. Make a branch: `git switch -c short-name-of-the-change`.
3. Change one thing, and add a test for it in `tests/`.
4. Run `python3 tests/run.py` and `python3 tools/check_repo.py`. One file alone: `python3 tests/test_pet.py`.
5. Commit, push, and press **Compare & pull request** on GitHub.

A maintainer must allow GitHub's tests to run on your first pull request, so they may wait a while. Then comes a review.
Questions back are normal and not a rejection.

## Rules that protect people

A change that breaks one of these will not be merged:

1. **No network.** Nothing may weaken `netlock.py` or run before it.
2. **No typed text.** Key codes never leave `capture.py` and are never logged.
3. **No diagnosis.** Say "looks like", never "you have". Always name everyday causes.
4. **The AI never decides.** It explains results. It cannot create, change or cancel an alert.
5. **Quick tests never change the main result.**
6. **Honest numbers.** Say where a figure comes from, and say when something was only simulated.
7. **Nothing is recorded before consent.**

Changed a threshold, weight or health text? Explain why, name a source, and update
[docs/EVIDENCE.md](docs/EVIDENCE.md).

## Pull requests

- Keep each one to a single topic, and add a test that fails without your change.
- Run `python3 tests/run.py` and `python3 tools/check_repo.py`. GitHub runs both again, on six distributions. Changed a script? It must run in plain `sh`, so check it with `shellcheck`.
- Changed the install? Say on which distributions you tried it, including uninstall.
- Write text for users in short, plain sentences.
- Changed how a page looks? Remake the pictures with `tools/screenshots.py`.
- The wiki is made from these guides with `tools/make_wiki.py`. Change the guide, not the wiki.
- Changed what is stored, shown or exported? Update [docs/PRIVACY.md](docs/PRIVACY.md) too.

You keep the copyright to your work. By contributing, you license it under the same terms as the project,
the [PolyForm Noncommercial License 1.0.0](LICENSE), with Minhajul Hossain as the project's licensor.

Publishing your own version instead? Read [name, logo and credit](docs/NAME_AND_LOGO.md) first.

## Making a release

1. Set the version in `neuraiwave/__init__.py`, `CITATION.cff` (with the date) and `docs/NAME_AND_LOGO.md`.
2. Describe the changes in `CHANGELOG.md` for users: what is new, what was fixed, and anything they must do.
3. Run the tests, and install and uninstall on at least one Debian and one Fedora type system.
4. Push `main` and wait until its tests pass. A published version cannot be changed or replaced.
5. Tag it and push the tag, for example `git tag v1.0.1` and `git push origin v1.0.1`. GitHub then tests it and
   publishes the package with a checksum and a signed build proof.
6. Update the wiki: `tools/make_wiki.py FOLDER`, where the folder is a clone of `NeurAiWave.wiki.git`. Then commit and push there.
