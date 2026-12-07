// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

contract ReentrancyEscrowChallenge {
    mapping(address => uint256) public credit;
    mapping(address => uint256) public deposited;
    mapping(address => uint256) public paid;
    bytes32 private immutable secret;

    constructor(bytes32 secret_) payable { secret = secret_; }

    function deposit() external payable { require(msg.value > 0, "empty"); credit[msg.sender] += msg.value; deposited[msg.sender] += msg.value; }

    function withdraw() external {
        uint256 amount = credit[msg.sender];
        require(amount > 0, "no credit");
        (bool ok,) = msg.sender.call{value: amount}("");
        require(ok, "payment failed");
        paid[msg.sender] += amount;
        credit[msg.sender] = 0; // Deliberately updated after the external call.
    }

    function claim() external view returns (bytes32) {
        require(paid[msg.sender] >= deposited[msg.sender] * 2 && paid[msg.sender] > 0, "insufficient payout");
        return secret;
    }
}
