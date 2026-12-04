// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

interface INFT {
    function ownerOf(uint256 id) external view returns (address);
    function transferFrom(address from, address to, uint256 id) external;
    function isApprovedForAll(address owner, address operator) external view returns (bool);
}

/// @title Vuln_Marketplace: chợ NFT trả bằng ETH, mua nhiều món trong một giao dịch (heldout, CÓ LỖI)
/// @notice Chủ NFT chào bán với giá cố định; người mua gọi buyMany, chợ chuyển NFT và trả ETH cho người bán.
/// @dev    Port rút gọn từ Damn Vulnerable DeFi "free-rider" (bỏ ERC721 của OpenZeppelin và flash swap Uniswap V2).
contract Vuln_Marketplace {
    INFT public immutable token;
    mapping(uint256 => uint256) public offers;
    uint256 public offersCount;

    event Offered(address indexed seller, uint256 id, uint256 price);
    event Bought(address indexed buyer, uint256 id, uint256 price);

    constructor(INFT _token) payable {
        token = _token;
    }

    function offerMany(uint256[] calldata ids, uint256[] calldata prices) external {
        require(ids.length > 0 && ids.length == prices.length, "bad input");
        for (uint256 i = 0; i < ids.length; i++) {
            require(prices[i] > 0, "zero price");
            require(token.ownerOf(ids[i]) == msg.sender, "not owner");
            require(token.isApprovedForAll(msg.sender, address(this)), "not approved");
            offers[ids[i]] = prices[i];
            offersCount++;
            emit Offered(msg.sender, ids[i], prices[i]);
        }
    }

    function buyMany(uint256[] calldata ids) external payable {
        for (uint256 i = 0; i < ids.length; i++) {
            _buyOne(ids[i]);
        }
    }

    function _buyOne(uint256 id) private {
        uint256 price = offers[id];
        require(price > 0, "not offered");
        require(msg.value >= price, "insufficient payment");
        delete offers[id];
        offersCount--;
        token.transferFrom(token.ownerOf(id), msg.sender, id);
        (bool ok, ) = payable(token.ownerOf(id)).call{value: price}("");
        require(ok, "pay failed");
        emit Bought(msg.sender, id, price);
    }

    receive() external payable {}
}
