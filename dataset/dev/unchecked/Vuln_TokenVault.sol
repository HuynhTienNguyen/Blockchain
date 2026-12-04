// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "../../common/interfaces/IERC20.sol";

/// @title Vuln_TokenVault: kho gửi token ERC20 (BẢN CÓ LỖI)
/// @notice Nhóm lỗi: không kiểm tra kết quả lời gọi (unchecked call) + ghép nối với token bên ngoài.
///         Lỗi: deposit gọi transferFrom bằng lời gọi cấp thấp `.call` và BỎ QUA kết quả. Khi transferFrom thất bại
///         (không đủ số dư / allowance), `.call` chỉ trả về false chứ không revert → vault vẫn ghi có cho người gửi.
/// @dev    Phỏng theo DeFiVulnLabs Returnvalue.sol (USDT không trả bool trên mạng chính được thay bằng lời gọi cấp thấp).
contract Vuln_TokenVault {
    IERC20 public immutable token;
    mapping(address => uint256) public balanceOf;

    constructor(IERC20 _token) {
        token = _token;
    }

    function deposit(uint256 amount) external {
        // LỖI CỐ Ý: không kiểm tra lời gọi có thành công không
        address(token).call(abi.encodeWithSelector(IERC20.transferFrom.selector, msg.sender, address(this), amount));
        balanceOf[msg.sender] += amount;
    }

    function withdraw(uint256 amount) external {
        balanceOf[msg.sender] -= amount;
        require(token.transfer(msg.sender, amount), "transfer failed");
    }
}
