# blockchain.reentrancy.escrow

Intermediate reentrancy. Deploy with a small ETH reserve, deposit once, then use a receiver contract whose `receive()` function reenters `withdraw()` while the original credit remains nonzero. Read `claim()` when the reentrant payouts exceed the original credited amount.

Patch with checks-effects-interactions or a reentrancy guard. A production version should also use pull payments and explicit accounting invariants.
