# Next Steps - April 10, 2026

## Where We Ended Today

- The current hybrid model is materially stronger than it was at the start of the day.
- Locked held-out audit:
  - matches: `12,143`
  - log loss: `0.550737`
  - Brier: `0.187929`
  - favorite accuracy: `70.09%`
- On the matched held-out market sample (`10,293` matches), the model is now ahead of market overall.
- The biggest breakthrough today came from fixing the `winner_mild` inactivity signal, which was not just too strong, but pointed the wrong way.
- A narrow outlier layer is now in place for:
  - `Jannik Sinner` always
  - `Carlos Alcaraz` always
  - `Novak Djokovic` only from `2017-01-01` through `2021-12-31`
- Outlier bounds testing showed the best current settings are:
  - shared boost: `0.7`
  - extra best-of-5 boost: `0.5`

## Important Caution

- Progress today was real, but confirmation bias risk is now higher than it was earlier in the project.
- We are now at the stage where:
  - broad historical improvements can coexist with specific live misses
  - small custom fixes can become overfitting if we are not disciplined
- The Sinner live-price reaction is a useful reminder:
  - the model can beat market historically and still look too soft on a specific current match

## Main Takeaways

- `winner_strong` inactivity needed targeted carveouts.
- `winner_mild` inactivity needed a sign flip.
- Age is not currently the next best global lever.
- Narrow `Clay::<22` age changes did not help.
- The remaining gaps look more granular now:
  - hard-court weakness
  - best-of-5 weakness relative to market
  - loser-rank buckets `26-50` and `51-100`
  - live-style pricing of outlier present-day elites, especially Sinner

## Best Immediate Next Step

- Do not keep adding broad model tweaks blindly tomorrow.
- First, set up a stricter anti-overfitting workflow:
  - define a more untouched evaluation block
  - keep using rolling held-out seasons
  - prefer fixes that help broadly, not just in one targeted slice

## Recommended Work Order For Tomorrow

1. Re-run the updated market diagnostic from the fully locked model and identify the next loudest weak spot after inactivity.
2. Prioritize one of these, in order:
   - `best-of-5`
   - `Hard`
   - loser rank `51-100`
   - loser rank `26-50`
3. Use the same process that worked today:
   - diagnose the weak spot deeply
   - test bounds
   - integrate only if it survives the full held-out audit
4. Keep live-smell checks in the loop:
   - especially for `Sinner`
   - also for any price that feels obviously off by tennis intuition

## What Not To Do Tomorrow

- Do not make broad age changes.
- Do not keep adding player-specific exceptions casually.
- Do not assume beating market historically means we are ready for daily live usage.
- Do not start real testing against market day-to-day yet without more freeze-discipline.

## Practical Interpretation

- The project is in a genuinely strong place.
- It is not finished.
- It is probably closer to:
  - `weeks` for serious paper-tracking
  - `months` for real-money trust
- The right mindset now is:
  - try to break the model
  - not just keep rewarding whatever won the last backtest
