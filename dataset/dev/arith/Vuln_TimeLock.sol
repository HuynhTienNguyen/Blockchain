// SPDX-License-Identifier: MIT
pragma solidity ^0.7.6;

/// @title Vuln_TimeLock: két gửi ETH khoá tối thiểu 1 tuần (BẢN CÓ LỖI)
/// @notice Nhóm lỗi: số học (tràn số, Solidity < 0.8 không tự kiểm tra).
///         Lỗi: increaseLockTime cộng thẳng vào lockTime; chọn số giây sao cho tổng tràn về 0 → rút ngay, phá khoá.
/// @dev    Port gần như nguyên bản từ DeFiVulnLabs Overflow.sol (giữ Solidity 0.7.6, không dùng SafeMath).
contract Vuln_TimeLock {
    mapping(address => uint256) public balances;
    mapping(address => uint256) public lockTime;

    function deposit() external payable {
        balances[msg.sender] += msg.value;
        lockTime[msg.sender] = block.timestamp + 1 weeks;
    }

    function increaseLockTime(uint256 _secondsToIncrease) public {
        lockTime[msg.sender] += _secondsToIncrease; // LỖI CỐ Ý: có thể tràn số
    }

    function withdraw() public {
        require(balances[msg.sender] > 0, "Insufficient funds");
        require(block.timestamp > lockTime[msg.sender], "Lock time not expired");
        uint256 amount = balances[msg.sender];
        balances[msg.sender] = 0;
        (bool sent, ) = msg.sender.call{value: amount}("");
        require(sent, "Failed to send Ether");
    }
}
