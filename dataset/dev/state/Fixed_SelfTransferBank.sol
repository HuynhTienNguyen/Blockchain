// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "../../common/interfaces/IERC20.sol";

/// @title Fixed_SelfTransferBank: bản ĐÃ SỬA của Vuln_SelfTransferBank
/// @notice Nhóm lỗi: trạng thái + số học.
///         Sửa: chặn tự chuyển cho chính mình.
/// @dev    Phỏng theo DeFiVulnLabs self-transfer.sol (bản gốc còn cho chuyển từ địa chỉ bất kỳ; ở đây chỉ từ msg.sender).
contract Fixed_SelfTransferBank {
    IERC20 public immutable token;
    mapping(address => uint256) private _balances;

    constructor(IERC20 _token) {
        token = _token;
    }

    function balanceOf(address account) external view returns (uint256) {
        return _balances[account];
    }

    function deposit(uint256 amount) external {
        _balances[msg.sender] += amount;
        require(token.transferFrom(msg.sender, address(this), amount), "transferFrom failed");
    }

    function withdraw(uint256 amount) external {
        _balances[msg.sender] -= amount;
        require(token.transfer(msg.sender, amount), "transfer failed");
    }

    function transfer(address to, uint256 amount) external {
        require(to != msg.sender, "self transfer"); // FIX: chặn tự chuyển
        uint256 fromBalance = _balances[msg.sender];
        uint256 toBalance = _balances[to];
        require(fromBalance >= amount, "insufficient");
        unchecked {
            _balances[msg.sender] = fromBalance - amount;
            _balances[to] = toBalance + amount;
        }
    }
}
