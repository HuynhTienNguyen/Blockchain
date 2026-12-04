// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "../../common/interfaces/IERC20.sol";

/// @title Vuln_Treasury (Solidity): bản đối chiếu của Vuln_Treasury.vy (BẢN CÓ LỖI)
/// @notice Lỗi: changeOwner để public, không kiểm tra người gọi (DeFiVulnLabs Visibility.sol, gần như nguyên bản).
contract Vuln_Treasury {
    IERC20 public token;
    address public owner;

    event OwnerChanged(address indexed oldOwner, address indexed newOwner);
    event Withdrawn(address indexed to, uint256 amount);

    constructor(IERC20 _token) {
        token = _token;
        owner = msg.sender;
    }

    /// LỖI CỐ Ý: không có kiểm tra msg.sender == owner.
    function setOwner(address _newOwner) public {
        emit OwnerChanged(owner, _newOwner);
        owner = _newOwner;
    }

    function withdrawAll(address _to) external {
        require(msg.sender == owner, "only owner");
        uint256 amount = token.balanceOf(address(this));
        require(token.transfer(_to, amount), "transfer failed");
        emit Withdrawn(_to, amount);
    }
}
