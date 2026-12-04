// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "../../common/interfaces/IERC20.sol";

/// @title Vuln_SelfTransferBank: ngân hàng token có chuyển khoản nội bộ (BẢN CÓ LỖI)
/// @notice Nhóm lỗi: trạng thái + số học.
///         Lỗi: transfer đọc số dư người gửi và người nhận vào biến tạm TRƯỚC rồi mới ghi. Khi tự chuyển cho chính mình
///         (to == msg.sender), lần ghi thứ hai dùng số dư cũ cộng thêm amount → số dư tăng gấp đôi lượng chuyển.
/// @dev    Phỏng theo DeFiVulnLabs self-transfer.sol (bản gốc còn cho chuyển từ địa chỉ bất kỳ; ở đây chỉ từ msg.sender).
contract Vuln_SelfTransferBank {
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
        // LỖI CỐ Ý: không chặn to == msg.sender, trong khi số dư được đọc vào biến tạm trước khi ghi
        uint256 fromBalance = _balances[msg.sender];
        uint256 toBalance = _balances[to];
        require(fromBalance >= amount, "insufficient");
        unchecked {
            _balances[msg.sender] = fromBalance - amount;
            _balances[to] = toBalance + amount;
        }
    }
}
