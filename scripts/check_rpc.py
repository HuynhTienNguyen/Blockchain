from web3 import Web3

w3 = Web3(Web3.HTTPProvider("http://127.0.0.1:8545"))
assert w3.is_connected(), "Không kết nối được tới Anvil RPC tại http://127.0.0.1:8545"
assert w3.eth.chain_id == 31337, f"Chain ID không khớp: {w3.eth.chain_id}"
print("Connected:", w3.is_connected())
print("Chain ID:", w3.eth.chain_id)
