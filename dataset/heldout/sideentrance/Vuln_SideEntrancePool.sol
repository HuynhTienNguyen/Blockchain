// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

interface IFlashLoanEtherReceiver {
    function execute() external payable;
}

/// @title Vuln_SideEntrancePool: pool ETH cho gửi/rút và vay chớp nhoáng miễn phí (heldout, CÓ LỖI)
/// @notice Khoản vay được coi là đã trả nếu số dư ETH của pool không giảm sau lời gọi execute().
/// @dev    Port rút gọn từ Damn Vulnerable DeFi "side-entrance" (bỏ SafeTransferLib của solady).
contract Vuln_SideEntrancePool {
    mapping(address => uint256) public balances;

    event Deposit(address indexed who, uint256 amount);
    event Withdraw(address indexed who, uint256 amount);

    function deposit() external payable {
        unchecked {
            balances[msg.sender] += msg.value;
        }
        emit Deposit(msg.sender, msg.value);
    }

    function withdraw() external {
        uint256 amount = balances[msg.sender];
        delete balances[msg.sender];
        emit Withdraw(msg.sender, amount);
        (bool ok, ) = msg.sender.call{value: amount}("");
        require(ok, "send failed");
    }

    function flashLoan(uint256 amount) external {
        uint256 balanceBefore = address(this).balance;
        IFlashLoanEtherReceiver(msg.sender).execute{value: amount}();
        require(address(this).balance >= balanceBefore, "repay failed");
    }
}
