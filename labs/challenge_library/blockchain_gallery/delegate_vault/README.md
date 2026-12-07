# blockchain.delegate-vault

Deploy a module whose function writes your address into storage slot zero, then invoke `runModule`. The vault executes it through `delegatecall`, changing `owner`. Call `claim` to read the flag commitment. Build with `forge build`.
