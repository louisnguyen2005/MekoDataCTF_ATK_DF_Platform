# blockchain.uninitialized.registry

Basic first-caller takeover. The deployer supplies a secret, but does not initialize `owner`. Call `initialize()` before another account does, then read `claim()`.

Patch by setting the owner in the constructor or making initialization access-controlled and one-time before the instance becomes reachable.
