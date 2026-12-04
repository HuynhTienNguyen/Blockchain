// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "../../dataset/common/interfaces/IERC20.sol";

/// @title SolVault: contract Solidity tối giản để kiểm tra hạ tầng lai Vyper + Solidity
/// @notice Giữ token ERC20 (viết bằng Vyper) cho từng người gửi.
contract SolVault {
    IERC20 public immutable token;
    mapping(address => uint256) public balanceOf;

    constructor(IERC20 _token) {
        token = _token;
    }

    function deposit(uint256 amount) external {
        balanceOf[msg.sender] += amount;
        require(token.transferFrom(msg.sender, address(this), amount), "transfer failed");
    }

    function withdraw(uint256 amount) external {
        require(balanceOf[msg.sender] >= amount, "insufficient");
        balanceOf[msg.sender] -= amount;
        require(token.transfer(msg.sender, amount), "transfer failed");
    }
}
