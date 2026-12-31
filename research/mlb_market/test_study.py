"""Engine parity on synthetic boundaries, nulls, opposite tokens and tied blocks."""

import os
import unittest
from pathlib import Path

import duckdb
from benchmark import DUCK_PAIR
from engine import Engine
from study import BARS, PAIR

TEST_BARS = """(SELECT * FROM values('game_pk UInt32, ms Int64, px Float64',
           (1, 10000, 0.5), (1, 40000, 0.6), (1, 43000, 0.7),
           (1, 73000, 0.8), (2, 39999, 0.2)))"""
TEST_PITCHES = """(SELECT * FROM values('game_pk UInt32,seq UInt16,start_ms Int64,end_ms Int64',
               (1,1,40000,43000), (1,2,40001,42999), (1,3,103001,105000), (3,1,40000,43000)))"""
EXPECTED = [
    (1, 1, 10000, 73000, 0.5, 0.8),
    (1, 2, 40000, 43000, 0.6, 0.7),
    (1, 3, None, None, None, None),
    (3, 1, None, None, None, None),
]


class TestPairs(unittest.TestCase):
    def test_duck(self):
        db = duckdb.connect()
        db.execute("CREATE TABLE pitches(game_pk int,seq int,start_ms bigint,end_ms bigint)")
        db.execute("CREATE TABLE bars(game_pk int,ms bigint,px double)")
        db.execute(
            "INSERT INTO pitches VALUES (1,1,40000,43000),(1,2,40001,42999),"
            "(1,3,103001,105000),(3,1,40000,43000)"
        )
        db.execute(
            "INSERT INTO bars VALUES (1,10000,0.5),(1,40000,0.6),(1,43000,0.7),"
            "(1,73000,0.8),(2,39999,0.2)"
        )
        self.assertEqual(db.execute(DUCK_PAIR + " ORDER BY 1,2").fetchall(), EXPECTED)

    @unittest.skipUnless(os.environ.get("MLB_LOCAL"), "Set MLB_LOCAL to test the local server")
    def test_clickhouse(self):
        db = Engine(Path(os.environ["MLB_LOCAL"]))
        sql = PAIR.replace("mlb.bars", TEST_BARS).replace("mlb.pitches", TEST_PITCHES)
        self.assertEqual([tuple(row.values()) for row in db.rows(sql + " ORDER BY 1,2")], EXPECTED)
        games = """(SELECT * FROM values('game_pk UInt32, market_id String, home_token UInt8',
                   (1,'a',2),(2,'b',1)))"""
        fills = """(SELECT * FROM values('market_id String,timestamp UInt32,nonusdc_side String,
                 price Float64,token_amount Float64', ('a',10,'token2',0.5,1),('a',10,'token1',0.1,3),
                 ('a',10,'token1',1,12),('a',10,'unknown',0.1,12),('b',10,'token1',0.3,1)))"""
        bars = db.rows(BARS.replace("mlb.moneylines", fills).replace("mlb.games", games) + " ORDER BY 1")
        self.assertEqual(len(bars), 2)
        self.assertAlmostEqual(bars[0]["px"], 0.8)
        self.assertAlmostEqual(bars[1]["px"], 0.3)
        self.assertEqual(bars[0]["fills"], 2)


if __name__ == "__main__":
    unittest.main()
