# blockchain.oracle.spot-price

Intermediate oracle manipulation. Deploy a `SpotOracle` and a funded vault. Deposit collateral, set an inflated spot quote through the unauthenticated oracle, borrow above the collateral's reference value, and call `claim()`.

Patch by using a trusted oracle with freshness and manipulation-resistance checks, and cap borrowing against a robust time-weighted price. Keep the mock vault funded in the local challenge deployment.
