"""Task C - Proof-of-Stake blockchain"""

import hashlib
import json
from dataclasses import dataclass, asdict, replace
import numpy as np

@dataclass
class Block:
    index: int # position in the chain
    timestamp: int # simulation hour
    transactions: list # transaction
    prev_hash: str # hash of the block before this one
    validator_id: int # who proposed the block
    hash: str = ""

    def compute_hash(self):
        """SHA-256 of everything in the block except the has itself."""
        content = [self.index, self.timestamp, [asdict(tx) for tx in self.transactions], self.prev_hash, self.validator_id]
        return hashlib.sha256(json.dumps(content).encode()).hexdigest()

@dataclass
class Validator:
    id: int
    stake: float # coins locked as a guarantee
    blocks: int = 0 # accepted blocks
    times_slashed: int = 0


class Blockchain:
    def __init__(self, n_validators=10, cheat_prob=0.1, reward=1.0, slash_share=0.2, seed=42):
        genesis = Block(0, -1, [], "0", -1)
        genesis.hash = genesis.compute_hash()
        self.chain = [genesis]
        self.rng = np.random.default_rng(seed)
        self.validators = [Validator(i, float(self.rng.uniform(10, 100))) for i in range(n_validators)]
        self.cheat_prob = cheat_prob # chance that the chosen validator cheats
        self.reward = reward # coins earned for an accepted block
        self.slash_share = slash_share # share of the stake lost for cheating

    def choose_validator(self):
        """Random choice where a bigger stake means a bigger chance."""
        stakes = np.array([v.stake for v in self.validators])
        return self.validators[self.rng.choice(len(stakes), p=stakes / stakes.sum())]

    def propose_block(self, transactions, step, validator):
        """The validator builds the next block. Sometimes it cheats by doubling a trade."""
        transactions = list(transactions)
        if transactions and self.rng.random() < self.cheat_prob:
            transactions[0] = replace(transactions[0], qty_kWh=transactions[0].qty_kWh * 2)

        block = Block(len(self.chain), step, transactions, self.chain[-1].hash, validator.id)
        block.hash = block.compute_hash()
        return block

    def check_block(self, block, agreed):
        """What each other validator checks before voting yes."""
        return (block.transactions == agreed and block.prev_hash == self.chain[-1].hash and block.hash == block.compute_hash())

    def is_approved(self, block, agreed):
        """The others vote. Accepted if yes votes hold more than 2/3 of their stake."""
        voters = [v for v in self.validators if v.id != block.validator_id]
        yes = sum(v.stake for v in voters if self.check_block(block, agreed))
        return yes > 2/3 * sum(v.stake for v in voters)

    def add_block(self, transactions, step):
        """Take the agreed trades of one hour and return the accepted block."""
        while True:
            validator = self.choose_validator()
            block = self. propose_block(transactions, step, validator)

            if self.is_approved(block, transactions):
                validator.stake += self.reward
                validator.blocks += 1
                self.chain.append(block)
                return block
            # rejected: the cheater loses stake and somebody else is chosen

            validator.stake -= self.slash_share * validator.stake
            validator.times_slashed += 1


    def is_valid(self):
        """Every block must have the right hash and point to the block before it."""
        for i, block in enumerate(self.chain):
            if block.hash != block.compute_hash():
                return False
            if i > 0 and block.prev_hash != self.chain[i - 1].hash:
                return False

        return True 


if __name__=="__main__":
    from bilateral import Transaction

    bc = Blockchain(cheat_prob=0.3) # to see slashing
    for hour in range(24):
        bc.add_block([Transaction(1, 2, 1.5, 0.15, hour)], hour)

    for v in bc.validators:
        print(f"Validator {v.id}: stake={v.stake:5.1f} blocks={v.blocks} slashed={v.times_slashed}")

    print("Blocks:", len(bc.chain), "|valid:", bc.is_valid())
    bc.chain[5].transactions[0].qty_kWh = 100 # someone tries to change and old trade
    print("After tampering | valid:", bc.is_valid())




# The idea: the hash is a fingerprint of the block, and each block also stores the previous block's
# fingerprint. If anyone changes an old trade, its fingerprint no longer matches and is_valid return False.

# asdict turns a trade into plain data, and json.dumps turns that into text, because sha256 only works on text converted to bytes.
# the genesis block is the first one. It has no real previous block, so it uses "0".
