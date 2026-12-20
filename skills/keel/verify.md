# Verify recipe template

`VERIFY.md` at the root of the owner's repo tells any agent how to reach the app the way a user does. It holds what every feature's check shares: how to launch, check, drive, capture and clean up. Each feature's own check stays in its brief, under Done means. The verifier writes the recipe after its first launch that works, and fixes it when a step turns out wrong. Copy from the line below and fill it with this repo's real commands, URLs and selectors.

---

# Verify <app>

## Launch

<The command that starts the app from an empty data folder, with migrations, seed data and the test user. Ready means usable, not a process that answers: the check that says so, such as a sign-in that works, not only a health URL.>

## Doctor

<One read-only check that this instance is worth driving: it is up, it is this checkout's build, the port belongs to this run, auth works. Run it before driving and whenever something looks off.>

## Drive

<How to act as a user: the URL and test user, the CLI on a real input, the request, or the library imported from a fresh script. Use roles, accessible names, data-testid and routes, never coordinates or generated class names.>

## Evidence

<What to capture and where. A CLI: the command, output and exit code. A screen: a screenshot and an accessibility snapshot. Stored data: read it back through a second, read-only path.>

## Cleanup

<How to stop what the run started, by process id, and remove scratch data. Never delete the evidence.>

## Gotchas

<Traps that waste or fake a run, such as a "Saved" message that shows before the write.>

## Journeys

<Main flows that later changes could break, such as sign-in, checkout or export: one heading each, with its steps and the result to see. Add one only when a check proved worth rerunning. A brief can then name a journey as what stays the same.>
