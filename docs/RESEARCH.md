# Study plan: typing wear and work strain

A draft to discuss with a supervisor or ethics board. Nothing here has been tested on people yet.

## The idea

People who sit at computers often get sore hands, tired eyes, and neck or back
pain. They usually notice late. This project asks:

> Does a person's typing wear down during long sittings, does it recover after a
> break, and do people with symptoms wear more or recover less?

Each person is compared with **themselves, within the same sitting**. That avoids
a 14-day baseline and most differences between people and keyboards.

## What is known, and the gap

| Known | Source |
|---|---|
| Typing got slower or less accurate over 2 hours in 22 office workers followed for 6 weeks | [de Jong 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC7537853) |
| Typing has been used to look for mental fatigue | [keystroke fatigue study](https://pmc.ncbi.nlm.nih.gov/articles/PMC11041424/) |
| Key press times were proposed as a stand-in for muscle fatigue | [CDC record](https://stacks.cdc.gov/view/cdc/200611/cdc_200611_DS1.pdf) |
| Digital eye symptoms are common: about 66% in a pooled estimate of 45 studies | [2023 meta-analysis](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9888747/) |
| Lower back and neck are among the areas computer users report most, hands and wrists among the least | [2024 review](https://pubmed.ncbi.nlm.nih.gov/38318034/) |

**Possible gap:** a short web search on 20 December 2026 found no study joining
within-sitting wear, recovery after breaks, and symptoms by body area in daily
use. That is not proof that none exists. Do a proper literature search (PubMed,
Scopus, IEEE Xplore) and check patents before calling it new.

## Hypotheses

1. Key-to-key time rises from the first 20 minutes to after 40 minutes of a sitting.
2. People with "several signs" in the hand or arm area show a larger rise in key hold time.
3. Breaks of 15 minutes or more restore typing better than breaks of 5 to 15 minutes.

Choose **one** as the main hypothesis and write the analysis down before
collecting data, for example on [OSF](https://osf.io).

## A first study

- **Who:** adults of 18 or over in two or three groups, such as developers, writers and gamers.
- **How long:** 4 weeks. Do the work strain check at the start and then weekly.
- **How many:** decide with a power calculation. Run a pilot first to learn how much people vary.
- **Reference:** add a validated questionnaire, with permission from its owner, and
  if possible an examination by a clinician. Without one of these you can only
  report links with self-reported symptoms, not accuracy.
- **Analysis:** a mixed model with sittings inside people, adjusted for hour of day, kind of work and age.

## What the app measures

| Item | Definition |
|---|---|
| Sitting | computer use without a gap of 5 minutes. On GNOME this includes mouse use, elsewhere only typing |
| Fresh and late | first 20 minutes, and everything after 40 minutes |
| Wear | middle change across sittings, needs 8 sittings. Shown when the 98% interval is above zero **and** the change is at least 4% (key-to-key time), 3% (hold time) or 1 per 100 keys (corrections) |
| Recovery | first 20 minutes after a break against the first 20 minutes before it |
| Symptom check | 16 questions and 6 warning signs, fixed rules in `checkin.py` |

In simulation, wear was flagged in 0 of 400 people without it. With typing slowing
10% per hour it was flagged in 160 of 160, and at 5% per hour in 90 of 160.
Simulated people are tidier than real ones, so expect worse.

## The break experiment

A randomised trial on one person (an "n-of-1" trial), built into the Strain page.

| Part | Choice |
|---|---|
| Length | 14 days of computer use, ended after 42 calendar days at the latest. A day runs from 04:00 |
| Random order | 7 pairs of days. In each pair a coin toss picks the day with reminders |
| Reminder days | a notification after 45 minutes of sitting, again every 20 minutes until a break |
| Other days | no reminders, work as usual |
| Main outcome | discomfort from 0 to 10, rated once a day |
| Background outcomes | tiredness, typing slowdown through the day, longest sitting. Never used for the verdict |
| Test | exact randomisation test, swapping days within pairs. Needs 5 rated days of each kind |
| Verdict | a difference only if p is 0.05 or less **and** it is at least 1 point |
| No peeking | no results, and no word on which kind of day it is, until the end |

Days are compared as assigned, whether or not the person took the breaks. The app also
says whether sittings really got shorter. Typing slowdown is measured over the whole day,
because reminders remove the long sittings that the wear measure needs.

Afterwards the person can keep reminders on every day. That switch is ignored while an
experiment runs. Reminders kept on before it starts may carry over into the first days.

In simulation with no real effect, the app claimed one in about 1% of experiments. It found
a 3-point effect in 98%, 2 points in 74% and 1 point in 19%. With 15% of ratings missing,
these fell to 75%, 54% and 16%. **So "no clear difference" does not mean breaks do not help.**

The person cannot be blinded, and effects of one day may carry into the next. To say
anything about people in general, combine many such trials, for example with a mixed model.

## Limits to state in any paper

- The questions and cut-offs are our own and **not validated**.
- A change of task (coding, then email) can look like wear.
- Watching a video or reading without touching anything for 5 minutes looks like a break.
- Game controllers may not be counted, and typing says little about mouse or pen strain.
- Volunteers with symptoms are more likely to join.
- Seeing your own results can change how you work.

## Rules before collecting data from others

- Get approval from an ethics committee or institutional review board. This is health data.
- Follow the data law where you are, such as India's DPDP Act or the GDPR.
- Give participants written information and let them leave at any time.
- Agree beforehand what happens when someone ticks a warning sign.
- Adults only. The app refuses study files for anyone who answered "Under 18".

## The study file

The app sends nothing. A participant saves a ZIP file and hands it over by their own
choice. It has a random code, and no letters, notes, names, dates or device names.
It is de-identified, **not guaranteed anonymous**. Encrypt it when you store or send it.

## Where the advice comes from

NHS pages, read on 20 December 2026: [carpal tunnel](https://www.nhs.uk/conditions/carpal-tunnel-syndrome/),
[back pain](https://www.nhs.uk/conditions/back-pain/), [blood clot in a leg](https://www.nhs.uk/conditions/deep-vein-thrombosis-dvt/),
[neck pain](https://www.nhs.uk/conditions/neck-pain-and-stiff-neck/), [repetitive strain](https://www.nhs.uk/conditions/repetitive-strain-injury-rsi/).
Advice on elbow nerves, thumb tendons, eyes, sleep and overload, and the tips per
kind of work, is general knowledge. Have a clinician review all of it.
