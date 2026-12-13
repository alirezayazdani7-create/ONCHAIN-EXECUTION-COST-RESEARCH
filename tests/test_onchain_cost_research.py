import unittest
from scripts.onchain_cost_research import number, pool_record, trade_record, words, pad_address, pad_uint

class CollectorTests(unittest.TestCase):
    def test_number(self):
        self.assertEqual(number("0.3"),0.3)
        self.assertIsNone(number(None))
        self.assertIsNone(number("n/a"))
    def test_missing_pool_data_stays_missing(self):
        r=pool_record({"attributes":{"address":"0xabc","pool_fee_percentage":"0.3"}})
        self.assertEqual(r["pool_address"],"0xabc")
        self.assertEqual(r["pool_fee_percentage"],0.3)
        self.assertIsNone(r["volume_usd_24h"])
    def test_trade_does_not_invent_price_impact(self):
        r=trade_record({"attributes":{"tx_hash":"0x123","volume_in_usd":"250"}})
        self.assertEqual(r["volume_in_usd"],250.0)
        self.assertIsNone(r["price_impact_percentage"])
    def test_abi_word_helpers(self):
        self.assertEqual(len(pad_address("0x"+"ab"*20)),64)
        self.assertEqual(len(pad_uint(123)),64)
        self.assertEqual(words("0x"+format(42,"064x")),[42])

if __name__=="__main__": unittest.main()
