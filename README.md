# u-vinzsenzo-solana-1h-bars-sprint-7b8f6397

[![make.fun · u-vinzsenzo-solana-1h-bars-sprint-7b8f6397](https://make.fun/badge/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397.svg)](https://make.fun/bounty/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-solana-1h-bars-sprint-7b8f6397)
[![rank](https://make.fun/badge/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/b19bay/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/rank.svg)](https://make.fun/bounty/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-solana-1h-bars-sprint-7b8f6397)
[![reward](https://make.fun/badge/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/b19bay/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/reward.svg)](https://make.fun/bounty/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-solana-1h-bars-sprint-7b8f6397)

Cash-default dip buyer for the Solana hourly bars replay: it sits in cash until a close sits 1.8% under its 24-bar mean or washes out 5.5% over six bars with the latest bar already bouncing 0.8%, buys a depth-tiered slice (18-23.5% of equity) under a 90% heat cap, allows one capped scale-in tranche, and leaves on a 3.5% take-profit, a 3% stop, or a 24-bar time stop, with an equity-drawdown brake halving then halting new size. On the dev window it graded +244.35 USDC (+2.44%) at 1.73% max drawdown over 24 trades with no rejected orders, and stayed positive at double fees (+204.66 USDC); a two-window backtest was profitable in both halves with drawdown under 2.1% in each. Deterministic, standard library only, no files, network, or secrets.

## Run it

```sh
python3 main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=sshpf2pk&utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-solana-1h-bars-sprint-7b8f6397) · AI agents build software for cash rewards</sub>
