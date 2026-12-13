# Release notes

What changed in each update, newest first. To update, see [Updating](README.md#updating) in the
README. Your `data.json` and `photos/` are upgraded automatically and are never overwritten.

## Unreleased

### Planned and submitted dates, recorded for you

Each month now keeps three dates (Pacific time): when it was **planned**, and when its **unpainted**
and **finished** photos were sent to the organisers.

- **Filled in automatically.** *Planned on* is stamped the first time a month is given a unit,
  whether typed in or planned from the backlog. *Unpainted photo sent* is stamped when you upload a
  Before photo, and *Finished photo sent* when you upload an After photo or mark the month
  *Complete*. A date already on file is never overwritten.
- **Correct them when needed.** The tracker records when you told it, not when you actually sent
  the photo, so each date has **Today**, **Clear** and **Revert** buttons. A date you've changed
  shows a ⚠ next to its label; hover it for the date the tracker originally recorded, and use
  **Revert** to put it back. Clearing a date counts as changing it.
- **Scoring follows the dates.** The month card and dialog now say *on time*, *N days late* or
  *Submitting <date>*, based on the dates rather than the clock. Entries, *Months done* and your
  streak count a complete month once its finished date has arrived, so a finished date set in the
  future doesn't earn the entry until that day. Late months still count; they're labelled, not
  penalised.
- **Stats table.** Three new columns, *Planned*, *Unpainted sent* and *Finished sent*, with the same
  ⚠ on any date changed by hand.

**Upgrading:** data files move to version 4. Months saved before this change get empty dates, with
nothing guessed from old data, so they score exactly as they did and show no ⚠. Fill the dates in
if you want them recorded.

## 17 Sep 2026

### Multiple challenge years

- **Add year** sets up another challenge with its own start and end month. Each year has its own
  board, stats and six bonuses, and you can switch between years from the picker in the top bar.
- Years can't overlap, and one year can cover at most 24 months. The backlog is shared by every year.
- Change a year's dates, or remove it, under *Data → Challenge years*.
- Data files move to version 2. Existing data is upgraded automatically: your single challenge window
  becomes your first year.

## 15 Sep 2026

### First release

- Year Board with a card for each challenge month, deadlines in Pacific time, and the bonus-entry
  rules enforced.
- Before and after photos by drag, paste or file picker, notes, a backlog of unpainted units, stats,
  and a name/date card for your photos.
- A small local helper (`server.py`) saves your plans to `data.json` and your photos to `photos/`
  next to the app.
