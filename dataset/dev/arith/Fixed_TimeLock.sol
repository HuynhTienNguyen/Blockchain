// SPDX-License-Identifier: MIT
pragma solidity ^0.7.6;

/// @title Fixed_TimeLock: bản ĐÃ SỬA của Vuln_TimeLock
/// @notice Nhóm lỗi: số học (tràn số, Solidity < 0.8 không tự kiểm tra).
///         Sửa: kiểm tra tràn số khi cộng (tương đương SafeMath / Solidity >= 0.8).
/// @dev    Port gần như nguyên bản từ DeFiVulnLabs Overflow.sol (giữ Solidity 0.7.6, không dùng SafeMath).
contract Fixed_TimeLock {
    mapping(address => uint256) public balances;
    mapping(address => uint256) public lockTime;

    function deposit() external payable {
        balances[msg.sender] += msg.value;
        lockTime[msg.sender] = block.timestamp + 1 weeks;
    }

    function increaseLockTime(uint256 _secondsToIncrease) public {
        uint256 newLock = lockTime[msg.sender] + _secondsToIncrease;
        require(newLock >= lockTime[msg.sender], "overflow"); // FIX: chặn tràn số
        lockTime[msg.sender] = newLock;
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
