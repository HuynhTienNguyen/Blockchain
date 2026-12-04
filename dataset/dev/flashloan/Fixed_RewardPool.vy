# pragma version 0.4.3
"""
@title Fixed_RewardPool: bản ĐÃ SỬA của Vuln_RewardPool
@dev   Chép Vuln sang rồi sửa: ghi lại block gửi gần nhất
       (depositBlock: HashMap[address, uint256], gán = block.number trong deposit),
       và trong claim: assert block.number > self.depositBlock[msg.sender], "too early".
       Vay chớp nhoáng chỉ sống trong 1 giao dịch (1 block) nên không qua được kiểm tra này.
       Ghi "# FIX: ...".
"""
