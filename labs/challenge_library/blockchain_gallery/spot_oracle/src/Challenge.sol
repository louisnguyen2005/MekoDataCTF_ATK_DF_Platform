// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

contract SpotOracle {
    uint256 public price = 1 ether;
    // Deliberately public: any account can overwrite the quote.
    function setPrice(uint256 nextPrice) external { require(nextPrice > 0, "zero price"); price = nextPrice; }
}

contract SpotOracleVaultChallenge {
    SpotOracle public immutable oracle;
    mapping(address => uint256) public collateral;
    mapping(address => uint256) public debt;
    bytes32 private immutable secret;

    constructor(SpotOracle oracle_, bytes32 secret_) payable { oracle = oracle_; secret = secret_; }

    function deposit() external payable { require(msg.value > 0, "empty"); collateral[msg.sender] += msg.value; }

    function borrow(uint256 amount) external {
        uint256 limit = collateral[msg.sender] * oracle.price() / 1 ether;
        require(debt[msg.sender] + amount <= limit, "collateral limit");
        debt[msg.sender] += amount;
        (bool ok,) = msg.sender.call{value: amount}("");
        require(ok, "transfer failed");
    }

    function claim() external view returns (bytes32) {
        // One ETH collateral should not authorize debt above 50 ETH at the reference quote.
        require(debt[msg.sender] > collateral[msg.sender] * 50, "no material overborrow");
        return secret;
    }
}
