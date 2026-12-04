// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "../../common/interfaces/IERC20.sol";

/// @title Fixed_Treasury (Solidity): bản ĐÃ SỬA của Vuln_Treasury.sol
/// @notice Sửa: setOwner chỉ owner hiện tại gọi được.
contract Fixed_Treasury {
    IERC20 public token;
    address public owner;

    event OwnerChanged(address indexed oldOwner, address indexed newOwner);
    event Withdrawn(address indexed to, uint256 amount);

    constructor(IERC20 _token) {
        token = _token;
        owner = msg.sender;
    }

    /// Đổi owner (chỉ owner).
    function setOwner(address _newOwner) public {
        require(msg.sender == owner, "only owner"); // FIX: kiểm tra quyền trước khi đổi owner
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
