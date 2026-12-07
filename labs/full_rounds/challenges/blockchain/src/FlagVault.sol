// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @notice Attack–Defense training target. A deliberately flawed reward vault:
///         withdraw() reads the full credit, sends ETH, then clears credit,
///         enabling repeated withdrawals during the callback.
///         The flag is never stored on-chain; an off-chain observer awards it
///         when withdrawals exceed deposits for the team's attacker contract.
contract FlagVault {
    mapping(address => uint256) public credit;
    address public immutable operator;
    bool public vaultSealed;

    event Deposited(address indexed player, uint256 amount);
    event Withdrawn(address indexed player, uint256 amount);
    event Sealed(address indexed operator);

    constructor() payable {
        operator = msg.sender;
        credit[msg.sender] = msg.value;
    }

    function deposit() external payable {
        require(!vaultSealed && msg.value != 0, "closed");
        credit[msg.sender] += msg.value;
        emit Deposited(msg.sender, msg.value);
    }

    function withdraw() external {
        uint256 amount = credit[msg.sender];
        require(!vaultSealed && amount != 0, "denied");
        // Intentionally vulnerable: nested calls see the same credit value.
        (bool ok,) = msg.sender.call{value: amount}("");
        require(ok, "transfer failed");
        credit[msg.sender] = 0;
        emit Withdrawn(msg.sender, amount);
    }

    function seal() external {
        require(msg.sender == operator, "operator only");
        vaultSealed = true;
        emit Sealed(msg.sender);
    }
}
