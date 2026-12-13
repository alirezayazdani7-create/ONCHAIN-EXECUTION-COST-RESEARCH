#!/usr/bin/env python3
"""Read-only Ethereum DEX pool and trade snapshot using GeckoTerminal."""
import argparse, json, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

API="https://api.geckoterminal.com/api/v2"
API_VERSION="20230203"

def fetch_json(url):
    for attempt in range(4):
        req=Request(url,headers={"Accept":f"application/json;version={API_VERSION}","User-Agent":"onchain-execution-cost-research/0.1"})
        try:
            with urlopen(req,timeout=25) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            if exc.code==429 and attempt<3:
                wait=number(exc.headers.get("Retry-After")) or (15*(attempt+1))
                time.sleep(min(wait,60))
                continue
            raise RuntimeError(f"Public data request failed: HTTP {exc.code}") from exc
        except (URLError,TimeoutError,json.JSONDecodeError) as exc:
            raise RuntimeError(f"Public data request failed: {type(exc).__name__}: {exc}") from exc
    raise RuntimeError("Public data request failed after rate-limit retries")

def number(value):
    if value is None or value=="": return None
    try: return float(value)
    except (TypeError,ValueError): return None

def pool_record(item):
    a=item.get("attributes") or {}; rel=item.get("relationships") or {}
    return {"pool_address":a.get("address"),"pool_name":a.get("name"),
      "pool_fee_percentage":number(a.get("pool_fee_percentage")),
      "volume_usd_24h":number((a.get("volume_usd") or {}).get("h24")),
      "reserve_in_usd":number(a.get("reserve_in_usd")),
      "dex":(rel.get("dex") or {}).get("data",{}).get("id")}

def trade_record(item):
    a=item.get("attributes") or {}
    return {"tx_hash":a.get("tx_hash"),"block_timestamp":a.get("block_timestamp"),
      "kind":a.get("kind"),"volume_in_usd":number(a.get("volume_in_usd")),
      "price_from_in_usd":number(a.get("price_from_in_usd")),
      "price_to_in_usd":number(a.get("price_to_in_usd")),
      "price_impact_percentage":number(a.get("price_impact_percentage")),
      "tx_from_address":a.get("tx_from_address")}

def collect(network="eth",dex="uniswap_v3",pool_count=2,trade_count=10,pause=8.0):
    endpoint=f"{API}/networks/{quote(network)}/dexes/{quote(dex)}/pools?sort=h24_volume_usd_desc&page=1"
    selected=(fetch_json(endpoint).get("data") or [])[:pool_count]
    pools=[]; weighted_sum=0.0; total_volume=0.0
    for item in selected:
        record=pool_record(item); address=record.get("pool_address"); trades=[]
        if address:
            detail_url=f"{API}/networks/{quote(network)}/pools/{quote(address,safe='')}"
            try:
                detail=fetch_json(detail_url).get("data") or {}
                detail_record=pool_record(detail)
                for key,value in detail_record.items():
                    if value is not None: record[key]=value
            except RuntimeError as exc: record["pool_detail_error"]=str(exc)
            if pause: time.sleep(pause)
            trade_url=f"{API}/networks/{quote(network)}/pools/{quote(address,safe='')}/trades?page=1"
            try: trades=[trade_record(x) for x in (fetch_json(trade_url).get("data") or [])[:trade_count]]
            except RuntimeError as exc: record["trade_collection_error"]=str(exc)
        record["network"]=network; record["observed_trade_count"]=len(trades); record["trades"]=trades
        vol=record.get("volume_usd_24h"); fee=record.get("pool_fee_percentage")
        if vol is not None and vol>0 and fee is not None:
            total_volume+=vol; weighted_sum+=vol*fee
        pools.append(record)
    return {"schema_version":"1.2","collected_at_utc":datetime.now(timezone.utc).isoformat(),
      "network":network,"dex":dex,"source":"GeckoTerminal public API",
      "source_endpoint":endpoint,"selection":"top pools by 24h USD volume on selected DEX",
      "requested_pool_count":pool_count,"returned_pool_count":len(pools),
      "requested_trades_per_pool":trade_count,
      "observed_trade_count":sum(p["observed_trade_count"] for p in pools),
      "fee_tier_coverage":sum(p["pool_fee_percentage"] is not None for p in pools),
      "pool_fee_volume_weighted_percentage":weighted_sum/total_volume if total_volume else None,
      "cost_components":{"pool_swap_fee":"pool detail fee metadata captured where available",
        "spread":None,"price_impact_slippage":None,"gas":None,"mev":None},
      "limitations":["This is a Uniswap/DEX-specific sample, not the whole on-chain market.",
        "Trade prints alone do not identify executable spread or realized slippage for a defined order size.",
        "Gas requires transaction receipts and timestamp-aligned ETH/USD prices.",
        "MEV is not inferred without separate attribution evidence.",
        "Pool fee metadata is not a complete trader-level execution cost."],"pools":pools}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--network",default="eth"); p.add_argument("--dex",default="uniswap_v3")
    p.add_argument("--pools",type=int,default=2); p.add_argument("--trades",type=int,default=10)
    p.add_argument("--pause",type=float,default=8.0); p.add_argument("--output",default="reports/latest.json")
    a=p.parse_args()
    if a.pools<1 or a.trades<0 or a.pause<0: p.error("--pools >= 1; --trades and --pause >= 0 required")
    report=collect(a.network,a.dex,a.pools,a.trades,a.pause); out=Path(a.output)
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(json.dumps({"output":str(out),"dex":report["dex"],"pools":report["returned_pool_count"],
      "trades":report["observed_trade_count"],"fee_tier_coverage":report["fee_tier_coverage"],
      "weighted_pool_fee_percentage":report["pool_fee_volume_weighted_percentage"]},indent=2))

if __name__=="__main__": main()
