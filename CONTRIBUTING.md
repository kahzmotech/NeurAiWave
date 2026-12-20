# Contributing

Thank you for helping. You do not need to be a programmer: clear bug reports, translations of
confusing wording, and tests on other distributions help a lot.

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

You keep the copyright to your work. By contributing, you license it under the same terms as the project,
the [PolyForm Noncommercial License 1.0.0](LICENSE), with Minhajul Hossain as the project's licensor.

Publishing your own version instead? Read [name, logo and credit](docs/NAME_AND_LOGO.md) first.

## Making a release

1. Set the version in `neuraiwave/__init__.py` and describe the changes in `CHANGELOG.md`.
2. Run the tests, and install and uninstall on at least one Debian and one Fedora type system.
3. Tag it and push the tag, for example `git tag v1.0.1` and `git push origin v1.0.1`. GitHub then tests it and
   publishes the package with a checksum and a signed build proof.
